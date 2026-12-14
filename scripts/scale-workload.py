#!/usr/bin/env python3
"""Measure concurrent status reads and optional configuration writes."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import hashlib
import json
import math
from pathlib import Path
import tempfile
import threading
import time
import uuid

from scale_common import (
    allocate_readers, allocate_writers, fail_main, legacy, load_manifest,
    make_pilot, nonnegative_int, positive_int, shape, verify_controller,
)


def rate(value):
    if value == "max":
        return None
    try:
        result = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected 0, a positive rate, or max") from exc
    if not math.isfinite(result) or result < 0:
        raise argparse.ArgumentTypeError("expected 0, a positive rate, or max")
    return result


def percentile(values, p):
    ordered = sorted(values)
    return ordered[math.ceil(p * len(ordered)) - 1] if ordered else None


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Readers run juju status and are spread across models. Writers update source
configuration and are spread across pairs; at most one writer uses each pair.
Do not run overlapping workloads on the same models.

Readers and writers start new calls only during the shared trial window.
In-flight calls drain afterward, and final tokens must converge. Throughput
counts only completions within the window; latency includes drained calls.
Results are saved in the printed directory.

Example (from the repository root):
  python3 scripts/scale-workload.py --manifest 4x4.json \\
    --readers 16 --writers 16 --write-rate 1 \\
    --duration 60 --trials 5 --trial-delay 60

This example runs 16 status readers and 16 writers, each writer targeting
one config call per second. To reduce read load, change --readers to 8;
the writer count stays at 16. Use --write-rate max for unpaced writes, or
--writers 0 --write-rate 0 for reads without writes.

Use the same command with a 16x1 manifest to compare layouts. This paired
16x1 test is not the historical 16-model dense split workload.
See scripts/README.md for setup, cleanup and measurement details.""",
    )
    parser.add_argument("--manifest", type=Path, required=True,
                        help="manifest from a completed scale-setup.py run")
    parser.add_argument("--readers", type=positive_int, required=True,
                        help="total concurrent status readers across all models")
    parser.add_argument("--writers", type=nonnegative_int, required=True,
                        help="total config writers (at most one per pair)")
    parser.add_argument("--write-rate", type=rate, required=True, metavar="RATE|max",
                        help="max calls/s per writer, max for unpaced, or 0 with no writers")
    parser.add_argument("--duration", type=positive_int, default=60, metavar="SECONDS",
                        help="measurement window in seconds per trial (default: 60)")
    parser.add_argument("--trials", type=positive_int, default=5,
                        help="number of trials on the same models (default: 5)")
    parser.add_argument("--trial-delay", type=nonnegative_int, default=60,
                        help="seconds between trials (default: 60)")
    parser.add_argument("--output-parent", type=Path,
                        help="existing parent for private results (default: system temporary directory)")
    args = parser.parse_args()
    if args.writers and args.write_rate == 0:
        raise ValueError("--write-rate 0 requires --writers 0")
    data = load_manifest(args.manifest)
    if not data["complete"] or any(not model["uuid"] for model in data["models"]):
        raise ValueError("setup is incomplete; inspect or clean up the manifest")
    workload = shape(data)
    models = [model["uuid"] for model in data["models"]]
    readers = allocate_readers(models, args.readers)
    writers = allocate_writers(models, workload.sources, args.writers)
    output = Path(tempfile.mkdtemp(prefix="scale-workload-", dir=args.output_parent))
    print(f"Results: {output}", flush=True)
    pilot = make_pilot(data, output)
    verify_controller(pilot, data)
    inventory = pilot.inventory()
    for model in data["models"]:
        entry = inventory.get(model["uuid"], {})
        if (entry.get("short-name") != model["name"] or entry.get("is-controller") is not False
                or entry.get("type") != "lxd"):
            raise ValueError(f"{model['name']}: model identity or type differs from manifest")

    manifest_hash = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    run_id = uuid.uuid4().hex[:8]
    metadata = {
        "started_utc": legacy.utc(), "manifest": str(args.manifest.resolve()),
        "manifest_sha256": manifest_hash, "deployment": data,
        "client_version": pilot.cli("version").strip(),
        "readers": readers, "writers": [{"model": model, "source": source}
                                        for model, source in writers],
        "write_rate_per_writer": "max" if args.write_rate is None else args.write_rate,
        "duration_seconds": args.duration, "trials": args.trials,
        "trial_delay": args.trial_delay,
    }
    (output / "run.json").write_text(json.dumps(metadata, indent=2) + "\n")

    # Verify placements, charm revisions, relations and current token convergence.
    tokens = {}
    for model in models:
        pilot.check_existing(model, workload)
        tokens[model] = {}
        for source in workload.sources:
            config = json.loads(pilot.cli("config", "-m", pilot.target(model),
                                          source, "--format=json"))
            token = config["settings"]["token"]["value"]
            if not isinstance(token, str):
                raise ValueError(f"{model}/{source}: token is not a string")
            tokens[model][source] = token

    for trial in range(1, args.trials + 1):
        if trial > 1 and args.trial_delay:
            time.sleep(args.trial_delay)
        phase = f"trial-{trial}"
        print(f"{phase}: readers={len(readers)} writers={len(writers)}", flush=True)
        gate, failed = threading.Event(), threading.Event()
        start = time.monotonic()
        stamp = legacy.utc()
        outcome = "error"

        def finish_time(function, *args):
            # Capture completion before measure writes the operation log.
            function(*args)
            return time.monotonic()

        def read(model, index):
            gate.wait()
            step = completed = 0
            while not failed.is_set() and time.monotonic() < deadline:
                step += 1
                finish = pilot.measure(phase, model, "status", f"{index}-{step}",
                                       finish_time, pilot.read_status,
                                       model, pilot.target(model), workload)
                completed += finish <= deadline
            return completed

        def write(model, source):
            gate.wait()
            step = completed = 0
            token = None
            while not failed.is_set():
                started = time.monotonic()
                if started >= deadline:
                    break
                step += 1
                token = f"{run_id}-{trial:x}-{step:x}"
                if len(token) > 20:
                    raise RuntimeError("writer token exceeded the charm's 20-character limit")
                finish = pilot.measure(phase, model, "config", f"{source}={token}",
                                       finish_time, pilot.cli, "config", "-m",
                                       pilot.target(model), source, f"token={token}")
                completed += finish <= deadline
                if args.write_rate is not None:
                    delay = min(started + 1 / args.write_rate, deadline) - time.monotonic()
                    if delay > 0:
                        failed.wait(min(delay, threading.TIMEOUT_MAX))
            if token is None and not failed.is_set():
                raise RuntimeError(f"{model}/{source}: writer did not issue a config change")
            return token, completed

        reads_in_window = writes_in_window = 0
        try:
            with ThreadPoolExecutor(max_workers=len(readers) + len(writers)) as pool:
                try:
                    reading = {pool.submit(read, model, i)
                               for i, model in enumerate(readers, 1)}
                    writing = {pool.submit(write, model, source): (model, source)
                               for model, source in writers}
                    stamp, start = legacy.utc(), time.monotonic()
                    deadline = start + args.duration
                    gate.set()
                    for future in as_completed(reading | writing.keys()):
                        result = future.result()
                        if future in reading:
                            reads_in_window += result
                        else:
                            model, source = writing[future]
                            tokens[model][source], completed = result
                            writes_in_window += completed
                finally:
                    failed.set()
                    gate.set()
            outcome = "ok"
        finally:
            elapsed = args.duration if outcome == "ok" else time.monotonic() - start
            legacy.append_csv(output / "phases.csv",
                              ("phase", "readers", "writers", "start_utc", "seconds", "result"),
                              (phase, len(readers), len(writers), stamp, f"{elapsed:.6f}", outcome))

        for model in models:
            pilot.measure(f"{phase}-settle", model, "wait-token", "",
                          pilot.converge, model, pilot.target(model), workload, tokens[model])

        with (output / "operations.csv").open(newline="") as stream:
            rows = [row for row in csv.DictReader(stream)
                    if row["phase"] == phase and row["result"] == "ok"]
        reads = [float(row["seconds"]) for row in rows if row["operation"] == "status"]
        writes = [float(row["seconds"]) for row in rows if row["operation"] == "config"]
        summary = {
            "trial": trial, "duration_seconds": elapsed,
            "reads_in_window": reads_in_window, "reads_including_drain": len(reads),
            "reads_per_second": reads_in_window / elapsed,
            "read_p50_seconds": percentile(reads, 0.5), "read_p95_seconds": percentile(reads, 0.95),
            "writes_in_window": writes_in_window, "writes_including_drain": len(writes),
            "writes_per_second": writes_in_window / elapsed,
            "config_p50_seconds": percentile(writes, 0.5), "config_p95_seconds": percentile(writes, 0.95),
        }
        legacy.append_csv(output / "summary.csv", tuple(summary), tuple(summary.values()))
        print(f"{phase}: {summary['reads_per_second']:.2f} reads/s; "
              f"{summary['writes_per_second']:.2f} writes/s; tokens converged", flush=True)


if __name__ == "__main__":
    fail_main(main)
