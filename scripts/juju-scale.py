#!/usr/bin/env python3
"""Measure a disposable workload on an already-bootstrapped LXD controller."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import uuid


SOURCE = "dummy-source"
BASE = "ubuntu@22.04"
CHANNEL = "latest/stable"
SOURCE_REVISION = 6
SINK_REVISION = 7
MACHINE = "0"
BOOT_TOKEN = "pilot-start"
POLL_SECONDS = 5


def bounded(low, high):
    def parse(value):
        number = int(value)
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"expected {low} through {high}")
        return number

    return parse


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def append_csv(path, header, row):
    with path.open("a", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        if stream.tell() == 0:
            writer.writerow(header)
        writer.writerow(row)


def model_names(run_id, count):
    return [f"scale-{run_id.hex[:16]}-{i}" for i in range(1, count + 1)]


class Pilot:
    def __init__(self, args, output):
        self.args = args
        self.output = output
        self.lock = threading.Lock()
        self.stop = threading.Event()

    def cli(self, *args, timeout=None):
        if self.stop.is_set():
            raise RuntimeError("phase stopped")
        try:
            result = subprocess.run(
                [self.args.juju, *args], capture_output=True, text=True,
                timeout=self.args.command_timeout if timeout is None else timeout,
            )
        except subprocess.TimeoutExpired as exc:
            detail = (exc.stderr or b"").decode(errors="replace").strip()
            raise RuntimeError(f"juju {args[0]} timed out: {detail}") from exc
        if result.returncode:
            raise RuntimeError(
                f"juju {' '.join(args)} exited {result.returncode}:\n"
                f"{result.stderr}{result.stdout}"
            )
        return result.stdout

    def target(self, model):
        return f"{self.args.controller}:{model}"

    def controller(self):
        details = json.loads(self.cli(
            "show-controller", self.args.controller, "--format=json",
        ))[self.args.controller]["details"]
        return {"uuid": str(uuid.UUID(details["uuid"])), "cloud": details["cloud"]}

    def inventory(self):
        models = json.loads(self.cli(
            "models", "-c", self.args.controller, "--format=json",
        ))["models"]
        return {entry["model-uuid"]: entry for entry in models}

    def measure(self, phase, model, operation, label, function, *args, **kwargs):
        start, stamp = time.monotonic(), utc()
        outcome = "error"
        try:
            result = function(*args, **kwargs)
            outcome = "ok"
            return result
        finally:
            duration = time.monotonic() - start
            with self.lock:
                append_csv(
                    self.output / "operations.csv",
                    ("phase", "model", "operation", "label", "start_utc", "seconds", "result"),
                    (phase, model, operation, label, stamp, f"{duration:.6f}", outcome),
                )

    def phase(self, phase, models, jobs, worker, *args):
        start, stamp = time.monotonic(), utc()
        print(f"{phase}: {len(models)} models, workers={jobs}", flush=True)
        outcome = "interrupted"
        try:
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                futures = {pool.submit(worker, model, *args): model for model in models}
                try:
                    for future in as_completed(futures):
                        future.result()
                except (Exception, KeyboardInterrupt) as exc:
                    self.stop.set()
                    for pending in futures:
                        pending.cancel()
                    if isinstance(exc, KeyboardInterrupt):
                        raise
                    outcome = "error"
                    model = futures[future]
                    with (self.output / "failure.log").open("a") as log:
                        print(f"{utc()} {phase} {model}: {exc}", file=log)
                    raise RuntimeError(f"{phase} {model}: {exc}") from exc
            outcome = "ok"
        finally:
            append_csv(
                self.output / "phases.csv",
                ("phase", "workers", "models", "start_utc", "seconds", "result"),
                (phase, jobs, len(models), stamp, f"{time.monotonic() - start:.6f}", outcome),
            )

    def setup(self, model, controller_id, apps):
        def measure(operation, label, command, *args):
            return self.measure("setup", model, operation, label, self.cli, command, *args)

        measure("add-model", "", "add-model", "-c", self.args.controller, "--no-switch", model)
        info, = json.loads(self.cli("show-model", self.target(model), "--format=json")).values()
        if info["short-name"] != model or info["controller-uuid"] != controller_id or info["is-controller"]:
            raise RuntimeError("new model identity did not match the run")
        model_id = str(uuid.UUID(info["model-uuid"]))
        (self.output / f"{model}.uuid").write_text(f"{model_id}\n")
        if info.get("type") != "lxd":
            raise RuntimeError(f"expected an LXD model, found {info.get('type')!r}")

        target = self.target(model_id)
        measure("add-machine", "", "add-machine", "-m", target,
                "--base", BASE, "--constraints", "virt-type=container")
        self.measure("setup", model, "wait-machine", "", self.converge, model, target)
        for app, count in apps.items():
            source = app == SOURCE
            charm = SOURCE if source else "dummy-sink"
            revision = SOURCE_REVISION if source else SINK_REVISION
            config = ["--config", f"token={BOOT_TOKEN}"] if source else []
            measure("deploy", app, "deploy", "-m", target, f"ch:juju-qa-{charm}", app,
                    "--base", BASE, "--channel", CHANNEL, "--revision", str(revision),
                    "-n", str(count), "--to", ",".join([MACHINE] * count), *config)
        for sink in apps:
            if sink != SOURCE:
                measure("integrate", sink, "integrate", "-m", target,
                        f"{SOURCE}:sink", f"{sink}:source")
        self.measure("setup", model, "wait-token", BOOT_TOKEN,
                     self.converge, model, target, apps, BOOT_TOKEN)

    def snapshot_ready(self, raw, apps, token):
        status = json.loads(raw)
        machines = status["machines"] or {}
        if set(machines) - {MACHINE}:
            raise RuntimeError("workload escaped its single machine")
        machine_status = machines.get(MACHINE, {}).get("juju-status", {}).get("current")
        if machine_status in ("error", "failed"):
            raise RuntimeError("machine failed; see saved status")
        if machine_status != "started":
            return False
        if apps is None:
            return True

        applications = status["applications"] or {}
        if set(applications) - apps.keys():
            raise RuntimeError("unexpected application in workload model")
        ready = True
        for app, count in apps.items():
            units = applications.get(app, {}).get("units") or {}
            if len(units) > count:
                raise RuntimeError(f"{app}: too many units")
            leaders = 0
            ready &= len(units) == count
            for unit in units.values():
                machine = unit.get("machine")
                if machine not in (None, MACHINE):
                    raise RuntimeError(f"{app}: unit escaped its placement")
                agent = unit.get("juju-status", {}).get("current")
                workload = unit.get("workload-status", {})
                if agent == "error" or workload.get("current") == "error":
                    raise RuntimeError(f"{app}: unit failed; see saved status")
                leaders += bool(unit.get("leader"))
                ready &= (machine == MACHINE and agent == "idle"
                          and workload.get("current") == "active"
                          and workload.get("message") == f"Token is {token}")
            ready &= leaders == 1
        return ready

    def converge(self, model, target, apps=None, token=None):
        deadline = time.monotonic() + self.args.ready_timeout
        while (remaining := deadline - time.monotonic()) > 0:
            raw = self.cli("status", "-m", target, "--format=json",
                           timeout=min(remaining, self.args.command_timeout))
            (self.output / f"{model}.status.json").write_text(raw)
            if self.snapshot_ready(raw, apps, token):
                return
            self.stop.wait(min(POLL_SECONDS, max(0, deadline - time.monotonic())))
        raise RuntimeError("convergence deadline exceeded; see saved status")

    def load(self, model, phase, apps, workload):
        target = self.target((self.output / f"{model}.uuid").read_text().strip())

        def read_status():
            raw = self.cli("status", "-m", target, "--format=json")
            applications = json.loads(raw)["applications"] or {}
            units = {name: app.get("units") or {} for name, app in applications.items()}
            if {name: len(members) for name, members in units.items()} != apps:
                (self.output / f"{model}.status.json").write_text(raw)
                raise RuntimeError("status returned an unexpected application or unit count")
            if any(
                unit.get(field, {}).get("current") == "error" or "status-error" in unit
                for members in units.values() for unit in members.values()
                for field in ("juju-status", "workload-status")
            ):
                (self.output / f"{model}.status.json").write_text(raw)
                raise RuntimeError("status reported a unit error")

        for step in range(1, self.args.rounds + 1):
            token = f"{phase}-{step}"
            if workload != "read":
                self.measure(phase, model, "config", token, self.cli,
                             "config", "-m", target, SOURCE, f"token={token}")
            if workload != "write":
                self.measure(phase, model, "status", token, read_status)

    def settle(self, model, phase, apps, token):
        target = self.target((self.output / f"{model}.uuid").read_text().strip())
        self.measure(phase, model, "wait-token", token, self.converge, model, target, apps, token)

    def cleanup(self, model):
        receipt = self.output / f"{model}.uuid"
        inventory = self.inventory()
        if not receipt.exists():
            if any(entry["short-name"] == model for entry in inventory.values()):
                raise RuntimeError("model exists without a recorded UUID; inspect manually")
            return
        model_id = str(uuid.UUID(receipt.read_text().strip()))
        if model_id not in inventory:
            if any(entry["short-name"] == model for entry in inventory.values()):
                raise RuntimeError("name exists under a different UUID; not touching it")
            print(f"{model}: already absent", flush=True)
            return
        entry = inventory[model_id]
        if entry["short-name"] != model or entry["is-controller"]:
            raise RuntimeError("model UUID/name mismatch or controller model; not touching it")
        self.measure("teardown", model, "destroy-model", "", self.cli,
                     "destroy-model", self.target(model_id), "--no-prompt",
                     timeout=self.args.destroy_timeout)
        if model_id in self.inventory():
            raise RuntimeError("model still appears in controller inventory")


def run(args):
    clients = list(dict.fromkeys(args.clients or [1, min(2, args.models)]))
    if any(not 1 <= jobs <= args.models for jobs in clients):
        raise ValueError("--clients values must be between 1 and --models")
    if args.models * (1 + args.sinks) > 64:
        raise ValueError("pilot limit is 64 units")
    apps = {SOURCE: 1}
    if args.layout == "dense":
        apps["dummy-sink"] = args.sinks
    else:
        apps.update({f"dummy-sink-{i}": 1 for i in range(1, args.sinks + 1)})

    output = Path(tempfile.mkdtemp(prefix="juju-scale-", dir=args.output_parent))
    print(f"Results: {output}", flush=True)
    pilot = Pilot(args, output)
    controller = pilot.controller()
    run_id = uuid.uuid4()
    models = model_names(run_id, args.models)
    if set(models) & {entry["short-name"] for entry in pilot.inventory().values()}:
        raise RuntimeError("a proposed model name already exists")
    jobs = min(args.models, args.setup_workers)
    (output / "run.json").write_text(json.dumps({
        "id": str(run_id), "started_utc": utc(), "case": args.case,
        "revision": args.revision, "juju": args.juju, "client_version": pilot.cli("version").strip(),
        "controller": args.controller, "controller_details": controller,
        "models": args.models, "model_names": models, "layout": args.layout, "apps_per_model": apps,
        "setup_workers": jobs, "clients": clients, "rounds_per_model": args.rounds,
        "trials": args.trials, "trial_delay_s": args.trial_delay, "workload": args.workload,
        "command_timeout_s": args.command_timeout, "ready_timeout_s": args.ready_timeout,
        "source_revision": SOURCE_REVISION, "sink_revision": SINK_REVISION,
        "channel": CHANNEL, "base": BASE,
    }, indent=2) + "\n")
    pilot.phase("setup", models, jobs, pilot.setup, controller["uuid"], apps)
    for trial in range(args.trials):
        if trial and args.trial_delay:
            print(f"Waiting {args.trial_delay}s before trial {trial + 1}", flush=True)
            time.sleep(args.trial_delay)
        offset = trial % len(clients)
        order = clients[offset:] + clients[:offset]
        for i, concurrency in enumerate(order, trial * len(clients) + 1):
            workloads = ("read", "write") if i % 2 else ("write", "read")
            for workload in workloads if args.workload == "split" else (args.workload,):
                phase = (f"load-{i}-c{concurrency}" if workload == "mixed"
                         else f"load-{workload}-{i}-c{concurrency}")
                pilot.phase(phase, models, concurrency, pilot.load, phase, apps, workload)
                if workload != "read":
                    settle = f"{phase}-settle"
                    pilot.phase(settle, models, jobs, pilot.settle,
                                settle, apps, f"{phase}-{args.rounds}")
    print(f"Workload passed; models retained for explicit cleanup: {output}")


def cleanup(args):
    info = json.loads((args.results / "run.json").read_text())
    if info["controller"] != args.controller:
        raise ValueError("controller name differs from the recorded target")
    pilot = Pilot(args, args.results)
    if pilot.controller()["uuid"] != info["controller_details"]["uuid"]:
        raise ValueError("controller UUID differs from the recorded target")
    count = info["models"]
    if not isinstance(count, int) or not 1 <= count <= 16:
        raise ValueError("invalid recorded model count")
    models = model_names(uuid.UUID(info["id"]), count)
    if models != info["model_names"]:
        raise ValueError("recorded model names do not match the run ID")
    pilot.phase("teardown", models, 1, pilot.cleanup)


def summary(args):
    groups = {}
    with (args.results / "operations.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            groups.setdefault((row["phase"], row["operation"]), []).append(row)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("phase", "operation", "ok", "errors", "p50_ms", "p95_ms", "max_ms"))
    for (phase, operation), rows in groups.items():
        good = sorted(float(row["seconds"]) * 1000 for row in rows if row["result"] == "ok")
        latencies = [f"{good[math.ceil(p * len(good)) - 1]:.1f}" for p in (0.50, 0.95, 1)] if good else [""] * 3
        writer.writerow((phase, operation, len(good), len(rows) - len(good), *latencies))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    measure = commands.add_parser("run", help="create and measure a disposable workload")
    clean = commands.add_parser("cleanup", help="time normal teardown of recorded models")
    report = commands.add_parser("summary", help="summarize operation latency as CSV")
    for sub in (measure, clean):
        sub.add_argument("--juju", required=True, help="path to the matching Juju client")
        sub.add_argument("--controller", required=True, help="registered disposable controller")
        sub.add_argument("--command-timeout", type=bounded(1, 900), default=120, metavar="SECONDS")
    measure.add_argument("--case", required=True, choices=("upstream", "poc-dqlite", "poc-postgresql"))
    measure.add_argument("--revision", required=True, help="source revision used to build client and agent")
    measure.add_argument("--layout", choices=("dense", "wide"), default="dense")
    measure.add_argument("--models", type=bounded(1, 16), default=2)
    measure.add_argument("--sinks", type=bounded(1, 8), default=3, help="sink units per model")
    measure.add_argument("--setup-workers", type=bounded(1, 4), default=2)
    measure.add_argument("--clients", type=bounded(1, 16), nargs="+", help="ordered load concurrency levels")
    measure.add_argument("--rounds", type=bounded(1, 50), default=10,
                         help="iterations per model per load phase")
    measure.add_argument("--workload", choices=("mixed", "read", "write", "split"), default="mixed",
                         help="mixed pairs, status only, config only, or alternating separate read/write phases")
    measure.add_argument("--trials", type=bounded(1, 20), default=1,
                         help="load sweeps reusing the same models, rotating client order each time")
    measure.add_argument("--trial-delay", type=bounded(0, 3600), default=0, metavar="SECONDS",
                         help="pause between load sweeps (excluded from load timing)")
    measure.add_argument("--ready-timeout", type=bounded(1, 1800), default=900, metavar="SECONDS")
    measure.add_argument("--output-parent", type=Path, help="existing parent for a private results directory")
    clean.add_argument("results", type=Path)
    clean.add_argument("--yes", action="store_true", required=True, help="confirm normal destruction")
    clean.add_argument("--destroy-timeout", type=bounded(1, 1800), default=900, metavar="SECONDS")
    report.add_argument("results", type=Path)
    args = parser.parse_args()
    try:
        {"run": run, "cleanup": cleanup, "summary": summary}[args.action](args)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"juju-scale: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
