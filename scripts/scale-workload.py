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

Each trial ends after all readers finish. Writers stop, in-flight writes
drain, and final tokens must converge. Read throughput excludes the drain
and convergence; config latency includes drained writes. Results are saved
in the printed directory.

Example (from the repository root):
  python3 scripts/scale-workload.py --manifest 4x4.json \\
    --readers 16 --writers 16 --write-rate 1 \\
    --reads-per-reader 30 --trials 5 --trial-delay 60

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
    parser.add_argument("--reads-per-reader", type=positive_int, default=30,
                        help="status calls per reader per trial (default: 30)")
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
        "reads_per_reader": args.reads_per_reader, "trials": args.trials,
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
        gate, done = threading.Event(), threading.Event()
        start = time.monotonic()
        stamp = legacy.utc()
        read_end = None
        outcome = "error"

        def read(model, index):
            gate.wait()
            for step in range(1, args.reads_per_reader + 1):
                if done.is_set():
                    raise RuntimeError("reader stopped after another worker failed")
                pilot.measure(phase, model, "status", f"{index}-{step}",
                              pilot.read_status, model, pilot.target(model), workload)
            return time.monotonic()

        def write(model, source):
            gate.wait()
            step = 0
            token = None
            completed = []
            while not done.is_set():
                started = time.monotonic()
                step += 1
                token = f"{run_id}-{trial:x}-{step:x}"
                if len(token) > 20:
                    raise RuntimeError("writer token exceeded the charm's 20-character limit")
                pilot.measure(phase, model, "config", f"{source}={token}", pilot.cli,
                              "config", "-m", pilot.target(model), source, f"token={token}")
                completed.append(time.monotonic())
                if args.write_rate is not None:
                    delay = max(0, 1 / args.write_rate - (time.monotonic() - started))
                    done.wait(min(delay, threading.TIMEOUT_MAX))
            if token is None:
                raise RuntimeError(f"{model}/{source}: writer did not issue a config change")
            return token, completed

        write_completions = []
        try:
            with ThreadPoolExecutor(max_workers=len(readers) + len(writers)) as pool:
                try:
                    reading = {pool.submit(read, model, i): model
                               for i, model in enumerate(readers, 1)}
                    writing = {pool.submit(write, model, source): (model, source)
                               for model, source in writers}
                    start, stamp = time.monotonic(), legacy.utc()
                    gate.set()
                    remaining = len(reading)
                    for future in as_completed(reading.keys() | writing.keys()):
                        result = future.result()
                        if future in reading:
                            read_end = max(read_end or start, result)
                            remaining -= 1
                            if remaining == 0:
                                done.set()
                        else:
                            model, source = writing[future]
                            tokens[model][source], completed = result
                            write_completions.extend(completed)
                finally:
                    done.set()
                    gate.set()
            outcome = "ok"
        finally:
            elapsed = (read_end if outcome == "ok" else time.monotonic()) - start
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
            "trial": trial, "read_seconds": elapsed, "reads": len(reads),
            "reads_per_second": len(reads) / elapsed,
            "read_p50_seconds": percentile(reads, 0.5), "read_p95_seconds": percentile(reads, 0.95),
            "writes_in_read_window": sum(completed <= read_end for completed in write_completions),
            "writes_including_drain": len(writes),
            "config_p50_seconds": percentile(writes, 0.5), "config_p95_seconds": percentile(writes, 0.95),
        }
        legacy.append_csv(output / "summary.csv", tuple(summary), tuple(summary.values()))
        print(f"{phase}: {summary['reads_per_second']:.2f} reads/s; "
              f"{len(writes)} writes including drain; tokens converged", flush=True)


if __name__ == "__main__":
    fail_main(main)
