#!/usr/bin/env python3
"""Measure a disposable workload on an already-bootstrapped LXD controller."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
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


def write_rate(value):
    rate = float(value)
    if not 0 <= rate <= 10 or (rate and rate < 0.01):
        raise argparse.ArgumentTypeError("expected 0 (disabled) or 0.01 through 10 writes/s")
    return rate


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class CommandError(RuntimeError):
    def __init__(self, message, output):
        super().__init__(message)
        self.output = output


def append_csv(path, header, row):
    with path.open("a", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        if stream.tell() == 0:
            writer.writerow(header)
        writer.writerow(row)


def model_names(run_id, count):
    return [f"scale-{run_id.hex[:16]}-{i}" for i in range(1, count + 1)]


@dataclass
class Workload:
    placements: dict[str, tuple[str, int]]
    sink_sources: dict[str, str]
    paired: bool = False

    @property
    def sources(self):
        return [app for app in self.placements if app not in self.sink_sources]

    @property
    def machines(self):
        return {machine for machine, _ in self.placements.values()}

    def metadata(self):
        info = {"apps_per_model": {app: count for app, (_, count) in self.placements.items()}}
        if self.paired:
            info.update(machines_per_model=len(self.machines),
                        placement={app: machine for app, (machine, _) in self.placements.items()},
                        sink_sources=self.sink_sources)
        return info

    def tokens_label(self, tokens):
        if not self.paired:
            return tokens[SOURCE]
        return " ".join(f"{source}={tokens[source]}" for source in self.sources)


class Pilot:
    def __init__(self, args, output):
        self.args = args
        self.output = output
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.recoveries = {"config-lock": 0, "hook-error": 0}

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
            raise CommandError(
                f"juju {' '.join(args)} exited {result.returncode}:\n"
                f"{result.stderr}{result.stdout}", result.stderr + result.stdout,
            )
        return result.stdout

    def record_recovery(self, kind, model, detail):
        with self.lock:
            self.recoveries[kind] += 1
            append_csv(
                self.output / "recoveries.csv",
                ("timestamp_utc", "kind", "model", "detail"),
                (utc(), kind, model, detail),
            )

    def config_with_recovery(self, model, source, token):
        timeout = getattr(self.args, "recovery_timeout", 0)
        if not timeout:
            return self.cli("config", "-m", self.target(model), source, f"token={token}")
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError(f"{source}: config lock recovery deadline exceeded")
            try:
                return self.cli("config", "-m", self.target(model), source, f"token={token}",
                                timeout=min(remaining, self.args.command_timeout))
            except CommandError as exc:
                if "database is locked" not in exc.output.lower():
                    raise
                self.record_recovery("config-lock", model, f"{source}: {exc.output.strip()}")
                if self.stop.wait(min(1, max(0, deadline - time.monotonic()))):
                    raise RuntimeError("phase stopped") from exc

    def is_locked_hook(self, instance, unit, workload, timeout):
        match = re.fullmatch(
            r'hook failed: "([^"]+)"(?: for ([a-z0-9]+(?:-[a-z0-9]+)*):'
            r'([a-z0-9]+(?:-[a-z0-9]+)*))?', workload.get("message", ""),
        )
        if (not match or not workload.get("since")
                or not re.fullmatch(r"juju-[a-z0-9]+-[0-9]+", instance)
                or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*/[0-9]+", unit)):
            return False
        try:
            since = datetime.strptime(workload["since"], "%d %b %Y %H:%M:%S%z")
        except ValueError:
            return False
        deadline = time.monotonic() + timeout

        def lxc(*args):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError("unit log lookup deadline exceeded")
            try:
                result = subprocess.run(
                    ["lxc", "exec", instance, "--", *args], capture_output=True, text=True,
                    timeout=min(remaining, self.args.command_timeout),
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(f"{unit}: unit log lookup timed out") from exc
            if result.returncode:
                raise RuntimeError(f"{unit}: unit log lookup failed: {result.stderr.strip()}")
            return result.stdout

        offset = lxc("date", "+%z").strip()
        if not re.fullmatch(r"[+-][0-9]{4}", offset):
            raise RuntimeError(f"{unit}: invalid machine time zone offset")
        filename = f"/var/log/juju/unit-{unit.replace('/', '-')}.log"
        raw = lxc("tail", "-n", "300", filename)
        records = []
        for index, line in enumerate(raw.splitlines()):
            parts = line.split(" ", 5)
            if len(parts) != 6 or parts[2] != "ERROR" or not parts[3].startswith("juju.worker.uniter"):
                continue
            timestamp = datetime.strptime(f"{parts[0]} {parts[1]} {offset}", "%Y-%m-%d %H:%M:%S %z")
            if timestamp >= since:
                records.append((timestamp, index, parts[3], parts[5]))
        if not records:
            return False
        _, _, module, message = max(records)
        if match.group(2):
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*-relation-changed", match.group(1)):
                return False
            pattern = (r'resolver loop error: executing operation "run relation-changed '
                       r'\([0-9]+; unit: '
                       + re.escape(match.group(2)) + r'/[0-9]+\) hook" for '
                       + re.escape(unit) + r': writing state: .*database is locked.*')
            return module == "juju.worker.uniter" and bool(re.fullmatch(
                pattern, message, flags=re.IGNORECASE,
            ))
        return (module == "juju.worker.uniter.operation"
                and f'hook "{match.group(1)}"' in message
                and "failed:" in message
                and "database is locked" in message.lower())

    def status_with_recovery(self, model, target, timeout):
        recovery_timeout = getattr(self.args, "recovery_timeout", 0)
        deadline = time.monotonic() + timeout
        recovery_deadline = None
        recorded = set()
        while True:
            remaining = deadline - time.monotonic()
            if recovery_deadline is not None:
                remaining = min(remaining, recovery_deadline - time.monotonic())
            if remaining <= 0:
                raise RuntimeError("unit hook recovery deadline exceeded")
            raw = self.cli("status", "-m", target, "--format=json",
                           timeout=min(remaining, self.args.command_timeout))
            if not recovery_timeout:
                return raw
            status = json.loads(raw)
            applications = status["applications"] or {}
            errors = []
            for app in applications.values():
                for name, unit in (app.get("units") or {}).items():
                    agent = unit.get("juju-status", {})
                    workload = unit.get("workload-status", {})
                    if agent.get("current") == "error" or "status-error" in unit:
                        raise RuntimeError(f"{name}: unexpected unit or status error")
                    if workload.get("current") == "error":
                        message = workload.get("message", "")
                        if not message.startswith("hook failed:"):
                            return raw
                        errors.append((name, workload))
            if not errors:
                return raw
            if recovery_deadline is None:
                recovery_deadline = time.monotonic() + recovery_timeout
            for name, workload in errors:
                remaining = min(deadline, recovery_deadline) - time.monotonic()
                app_name = name.rsplit("/", 1)[0]
                unit = applications[app_name]["units"][name]
                machine = (status.get("machines") or {}).get(unit.get("machine"), {})
                instance = machine.get("instance-id", "")
                if remaining <= 0 or not self.is_locked_hook(
                        instance, name, workload, min(remaining, self.args.command_timeout)):
                    (self.output / f"{model}.status.json").write_text(raw)
                    raise RuntimeError(f"{name}: hook error not confirmed as database locked")
                identity = (name, workload["message"], workload["since"])
                if identity not in recorded:
                    self.record_recovery("hook-error", model, f"{name}: {workload['message']}")
                    recorded.add(identity)
            remaining = min(deadline, recovery_deadline) - time.monotonic()
            if remaining <= 0:
                raise RuntimeError("unit hook recovery deadline exceeded: "
                                   + "; ".join(name for name, _ in errors))
            if self.stop.wait(min(2, remaining)):
                raise RuntimeError("phase stopped")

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

    def setup(self, model, controller_id, shape):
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
        machines = shape.machines
        quantity = ("-n", str(len(machines))) if len(machines) > 1 else ()
        measure("add-machine", "", "add-machine", "-m", target,
                "--base", BASE, "--constraints", "virt-type=container", *quantity)
        self.measure("setup", model, "wait-machine", "", self.converge, model, target, shape)
        for app, (machine, count) in shape.placements.items():
            source = app not in shape.sink_sources
            charm = "dummy-source" if source else "dummy-sink"
            revision = SOURCE_REVISION if source else SINK_REVISION
            config = ["--config", f"token={BOOT_TOKEN}"] if source else []
            measure("deploy", app, "deploy", "-m", target, f"ch:juju-qa-{charm}", app,
                    "--base", BASE, "--channel", CHANNEL, "--revision", str(revision),
                    "-n", str(count), "--to", ",".join([machine] * count), *config)
        for sink, source in shape.sink_sources.items():
            measure("integrate", sink, "integrate", "-m", target,
                    f"{source}:sink", f"{sink}:source")
        self.measure("setup", model, "wait-token", BOOT_TOKEN,
                     self.converge, model, target, shape, dict.fromkeys(shape.sources, BOOT_TOKEN))

    def snapshot_ready(self, raw, shape, tokens):
        status = json.loads(raw)
        machines = status["machines"] or {}
        expected = shape.machines
        if set(machines) - expected:
            raise RuntimeError("unexpected machine in workload model")
        states = {machine.get("juju-status", {}).get("current") for machine in machines.values()}
        if states & {"error", "failed"}:
            raise RuntimeError("machine failed; see saved status")
        if set(machines) != expected or states != {"started"}:
            return False
        if tokens is None:
            return True

        applications = status["applications"] or {}
        if set(applications) - shape.placements.keys():
            raise RuntimeError("unexpected application in workload model")
        ready = True
        for app, (placement, count) in shape.placements.items():
            source = shape.sink_sources.get(app, app)
            token = tokens[source]
            units = applications.get(app, {}).get("units") or {}
            if len(units) > count:
                raise RuntimeError(f"{app}: too many units")
            leaders = 0
            ready &= len(units) == count
            for unit in units.values():
                machine = unit.get("machine")
                if machine not in (None, placement):
                    raise RuntimeError(f"{app}: unit escaped its placement")
                agent = unit.get("juju-status", {}).get("current")
                workload = unit.get("workload-status", {})
                if agent == "error" or workload.get("current") == "error":
                    raise RuntimeError(f"{app}: unit failed; see saved status")
                leaders += bool(unit.get("leader"))
                ready &= (machine == placement and agent == "idle"
                          and workload.get("current") == "active"
                          and workload.get("message") == f"Token is {token}")
            ready &= leaders == 1
        if ready and shape.paired:
            self.check_pair_relations(applications, shape)
        return ready

    def check_pair_relations(self, applications, shape):
        expected = {app: set() for app in shape.placements}
        for sink, source in shape.sink_sources.items():
            expected[source].add(("sink", sink))
            expected[sink].add(("source", source))
        for app, relations in expected.items():
            actual = {
                (endpoint, peer["related-application"])
                for endpoint, peers in (applications[app].get("relations") or {}).items()
                for peer in peers
            }
            if actual != relations:
                raise RuntimeError(f"{app}: unexpected pair relations; see saved status")

    def converge(self, model, target, shape, tokens=None):
        deadline = time.monotonic() + self.args.ready_timeout
        while (remaining := deadline - time.monotonic()) > 0:
            raw = self.status_with_recovery(model, target, remaining)
            (self.output / f"{model}.status.json").write_text(raw)
            if self.snapshot_ready(raw, shape, tokens):
                return
            self.stop.wait(min(POLL_SECONDS, max(0, deadline - time.monotonic())))
        raise RuntimeError("convergence deadline exceeded; see saved status")

    def read_status(self, model, target, shape):
        raw = self.status_with_recovery(model, target, self.args.command_timeout)
        applications = json.loads(raw)["applications"] or {}
        units = {name: app.get("units") or {} for name, app in applications.items()}
        if ({name: len(members) for name, members in units.items()}
                != {app: count for app, (_, count) in shape.placements.items()}):
            (self.output / f"{model}.status.json").write_text(raw)
            raise RuntimeError("status returned an unexpected application or unit count")
        if any(
            unit.get(field, {}).get("current") == "error" or "status-error" in unit
            for members in units.values() for unit in members.values()
            for field in ("juju-status", "workload-status")
        ):
            (self.output / f"{model}.status.json").write_text(raw)
            raise RuntimeError("status reported a unit error")

    def load(self, model, phase, shape, workload):
        target = self.target((self.output / f"{model}.uuid").read_text().strip())
        for step in range(1, self.args.rounds + 1):
            token = f"{phase}-{step}"
            if workload != "read":
                self.measure(phase, model, "config", token, self.cli,
                             "config", "-m", target, SOURCE, f"token={token}")
            if workload != "write":
                self.measure(phase, model, "status", token, self.read_status, model, target, shape)

    def check_existing(self, model, shape):
        target = self.target(model)
        raw = self.cli("status", "-m", target, "--format=json")
        (self.output / f"{model}.status.json").write_text(raw)
        applications = json.loads(raw)["applications"] or {}
        for app in shape.placements:
            expected = (("juju-qa-dummy-source", SOURCE_REVISION) if app not in shape.sink_sources
                        else ("juju-qa-dummy-sink", SINK_REVISION))
            entry = applications.get(app, {})
            if (entry.get("charm"), entry.get("charm-rev")) != expected:
                raise RuntimeError(f"{app}: expected benchmark charm {expected[0]} rev {expected[1]}")
        if shape.paired:
            self.check_pair_relations(applications, shape)
        tokens = {}
        for source in shape.sources:
            config = json.loads(self.cli("config", "-m", target, source, "--format=json"))
            token = config["settings"]["token"]["value"]
            if not isinstance(token, str):
                raise RuntimeError(f"{source}: expected a string token")
            tokens[source] = token
        self.measure("preflight", model, "wait-token", "existing",
                     self.converge, model, target, shape, tokens)

    def concurrent_reads(self, phase, models, clients, shape, token_prefix):
        readers = len(models) * clients
        sources = shape.sources if self.args.writes_per_second else []
        writers = len(models) * len(sources)
        print(f"{phase}: {len(models)} models, readers={readers}, writers={writers}", flush=True)
        start_gate = threading.Event()
        done = threading.Event()

        def read(model, client):
            start_gate.wait()
            for step in range(1, self.args.rounds + 1):
                if self.stop.is_set():
                    return
                self.measure(phase, model, "status", f"{client}-{step}",
                             self.read_status, model, self.target(model), shape)
            return time.monotonic()

        def write(model, source, index):
            start_gate.wait()
            token = None
            step = 0
            while not done.is_set():
                started = time.monotonic()
                step += 1
                token = (f"{token_prefix}-{index:x}-{step:x}" if shape.paired
                         else f"{token_prefix}-{step:x}")
                label = f"{source}={token}" if shape.paired else token
                self.measure(phase, model, "config", label,
                             self.config_with_recovery, model, source, token)
                done.wait(max(0, 1 / self.args.writes_per_second - (time.monotonic() - started)))
            return token

        start, stamp = time.monotonic(), utc()
        read_end = tokens = None
        outcome = "interrupted"
        try:
            with ThreadPoolExecutor(max_workers=readers + writers) as pool:
                reading, writing = {}, {}
                try:
                    for model in models:
                        for index, source in enumerate(sources, 1):
                            writing[pool.submit(write, model, source, index)] = (model, source)
                        for client in range(1, clients + 1):
                            reading[pool.submit(read, model, client)] = model
                    start, stamp = time.monotonic(), utc()
                    start_gate.set()
                    pending_readers = readers
                    tokens = {}
                    for future in as_completed(reading.keys() | writing.keys()):
                        model, source = (reading[future], None) if future in reading else writing[future]
                        try:
                            value = future.result()
                            if future in reading:
                                read_end = max(read_end or start, value)
                                pending_readers -= 1
                                if not pending_readers:
                                    done.set()
                            elif value is None:
                                raise RuntimeError(f"{source}: writer did not issue a config change")
                            else:
                                tokens.setdefault(model, {})[source] = value
                        except Exception as exc:
                            outcome = "error"
                            with (self.output / "failure.log").open("a") as log:
                                print(f"{utc()} {phase} {model}: {exc}", file=log)
                            raise RuntimeError(f"{phase} {model}: {exc}") from exc
                except BaseException:
                    self.stop.set()
                    raise
                finally:
                    done.set()
                    start_gate.set()
            outcome = "ok"
            return tokens
        finally:
            end = read_end if outcome == "ok" else time.monotonic()
            append_csv(
                self.output / "phases.csv",
                ("phase", "workers", "models", "start_utc", "seconds", "result"),
                (phase, readers, len(models), stamp, f"{end - start:.6f}", outcome),
            )

    def settle(self, model, phase, shape, token):
        target = self.target((self.output / f"{model}.uuid").read_text().strip())
        self.measure(phase, model, "wait-token", token, self.converge, model, target, shape,
                     {SOURCE: token})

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


def workload_shape(args, model_count):
    if args.layout == "paired":
        if args.sinks is not None:
            raise ValueError("--sinks does not apply to the paired layout")
        placements, relations = {}, {}
        for i, suffix in enumerate("abcd"[:args.pairs_per_model or 4]):
            source, sink = f"dummy-source-{suffix}", f"dummy-sink-{suffix}"
            placements[source] = placements[sink] = (str(i), 1)
            relations[sink] = source
        shape = Workload(placements, relations, paired=True)
    else:
        if args.pairs_per_model is not None:
            raise ValueError("--pairs-per-model requires --layout paired")
        sinks = args.sinks or 3
        placements = {SOURCE: (MACHINE, 1)}
        if args.layout == "dense":
            placements["dummy-sink"] = (MACHINE, sinks)
        else:
            placements.update({f"dummy-sink-{i}": (MACHINE, 1) for i in range(1, sinks + 1)})
        shape = Workload(placements, {app: SOURCE for app in placements if app != SOURCE})
    if model_count * sum(count for _, count in shape.placements.values()) > 64:
        raise ValueError("pilot limit is 64 units")
    return shape


def run(args):
    setup_only = args.workload == "setup-only"
    if args.layout == "paired" and not setup_only:
        raise ValueError("use --workload setup-only with --layout paired, then measure with attach")
    if setup_only and args.clients is not None:
        raise ValueError("--clients does not apply to --workload setup-only")
    clients = [] if setup_only else list(dict.fromkeys(args.clients or [1, min(2, args.models)]))
    if any(not 1 <= jobs <= args.models for jobs in clients):
        raise ValueError("--clients values must be between 1 and --models")
    shape = workload_shape(args, args.models)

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
        "models": args.models, "model_names": models, "layout": args.layout, **shape.metadata(),
        "setup_workers": jobs, "clients": clients, "rounds_per_model": args.rounds,
        "trials": args.trials, "trial_delay_s": args.trial_delay, "workload": args.workload,
        "command_timeout_s": args.command_timeout, "ready_timeout_s": args.ready_timeout,
        "source_revision": SOURCE_REVISION, "sink_revision": SINK_REVISION,
        "channel": CHANNEL, "base": BASE,
    }, indent=2) + "\n")
    pilot.phase("setup", models, jobs, pilot.setup, controller["uuid"], shape)
    if setup_only:
        print(f"Setup passed; models retained for attach or explicit cleanup: {output}")
        return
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
                pilot.phase(phase, models, concurrency, pilot.load, phase, shape, workload)
                if workload != "read":
                    settle = f"{phase}-settle"
                    pilot.phase(settle, models, jobs, pilot.settle,
                                settle, shape, f"{phase}-{args.rounds}")
    print(f"Workload passed; models retained for explicit cleanup: {output}")


def attach(args):
    models = [str(uuid.UUID(model)) for model in args.model_uuids]
    if len(models) > 16 or len(models) != len(set(models)):
        raise ValueError("expected one to 16 distinct workload model UUIDs")
    shape = workload_shape(args, len(models))
    writers_per_model = len(shape.sources) if args.writes_per_second else 0
    clients = list(dict.fromkeys(args.clients_per_model))
    output = Path(tempfile.mkdtemp(prefix="juju-scale-", dir=args.output_parent))
    print(f"Results: {output}", flush=True)
    pilot = Pilot(args, output)
    controller = pilot.controller()
    inventory = pilot.inventory()
    for model in models:
        entry = inventory.get(model, {})
        if entry.get("is-controller") is not False or entry.get("type") != "lxd":
            raise ValueError(f"{model}: expected an existing LXD workload model on {args.controller}")
    run_id = uuid.uuid4()
    (output / "run.json").write_text(json.dumps({
        "id": str(run_id), "started_utc": utc(), "mode": "attach", "case": args.case,
        "revision": args.revision, "juju": args.juju, "client_version": pilot.cli("version").strip(),
        "controller": args.controller, "controller_details": controller,
        "models": len(models), "model_names": [inventory[model]["short-name"] for model in models],
        "model_uuids": models, "layout": args.layout, **shape.metadata(),
        "clients_per_model": clients, "rounds_per_client": args.rounds,
        "writers_per_model": writers_per_model,
        "writes_per_second_per_model": writers_per_model * args.writes_per_second,
        **({"writes_per_second_per_writer": args.writes_per_second} if shape.paired else {}),
        "trials": args.trials, "trial_delay_s": args.trial_delay, "workload": "read",
        "command_timeout_s": args.command_timeout, "ready_timeout_s": args.ready_timeout,
        "recovery_timeout_s": args.recovery_timeout,
        "source_revision": SOURCE_REVISION, "sink_revision": SINK_REVISION,
    }, indent=2) + "\n")
    check_workers = min(len(models), 4)
    pilot.phase("preflight", models, check_workers, pilot.check_existing, shape)
    token_id = run_id.hex[:8] if shape.paired else run_id.hex[:10]
    for trial in range(args.trials):
        if trial and args.trial_delay:
            print(f"Waiting {args.trial_delay}s before trial {trial + 1}", flush=True)
            time.sleep(args.trial_delay)
        offset = trial % len(clients)
        for i, count in enumerate(clients[offset:] + clients[:offset], trial * len(clients) + 1):
            phase = f"load-read-{i}-m{count}"
            # The benchmark charms report only the first 20 token characters.
            tokens = pilot.concurrent_reads(phase, models, count, shape, f"{token_id}-{i:x}")
            if tokens:
                settle = f"{phase}-settle"

                def check(model):
                    pilot.measure(settle, model, "wait-token", shape.tokens_label(tokens[model]),
                                  pilot.converge, model, pilot.target(model), shape, tokens[model])

                pilot.phase(settle, models, check_workers, check)
    if any(pilot.recoveries.values()):
        print(f"Workload completed with recoveries {pilot.recoveries}; "
              f"existing models retained: {output}")
    else:
        print(f"Workload passed; existing models retained: {output}")


def cleanup(args):
    info = json.loads((args.results / "run.json").read_text())
    if info.get("mode") == "attach":
        raise ValueError("cleanup cannot destroy models from an attach run")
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
    existing = commands.add_parser("attach", help="measure concurrent reads on existing workload models")
    clean = commands.add_parser("cleanup", help="time normal teardown of recorded models")
    report = commands.add_parser("summary", help="summarize operation latency as CSV")
    for sub in (measure, existing, clean):
        sub.add_argument("--juju", required=True, help="path to the matching Juju client")
        sub.add_argument("--controller", required=True, help="registered disposable controller")
        sub.add_argument("--command-timeout", type=bounded(1, 900), default=120, metavar="SECONDS")
    for sub in (measure, existing):
        sub.add_argument("--case", required=True, choices=("upstream", "poc-dqlite", "poc-postgresql"))
        sub.add_argument("--revision", required=True, help="source revision used to build client and agent")
        sub.add_argument("--layout", choices=("dense", "wide", "paired"), default="dense")
        sub.add_argument("--sinks", type=bounded(1, 8), help="sink units per dense/wide model (default 3)")
        sub.add_argument("--pairs-per-model", type=bounded(1, 4),
                         help="one source/sink pair per container in paired models (default 4)")
        sub.add_argument("--trials", type=bounded(1, 20), default=1,
                         help="load sweeps reusing the same models, rotating client order each time")
        sub.add_argument("--trial-delay", type=bounded(0, 3600), default=0, metavar="SECONDS",
                         help="pause between load sweeps (excluded from load timing)")
        sub.add_argument("--ready-timeout", type=bounded(1, 1800), default=900, metavar="SECONDS")
        sub.add_argument("--output-parent", type=Path, help="existing parent for a private results directory")
    measure.add_argument("--models", type=bounded(1, 16), default=2)
    measure.add_argument("--setup-workers", type=bounded(1, 4), default=2)
    measure.add_argument("--clients", type=bounded(1, 16), nargs="+", help="ordered load concurrency levels")
    measure.add_argument("--rounds", type=bounded(1, 50), default=10,
                         help="iterations per model per load phase")
    measure.add_argument("--workload", choices=("mixed", "read", "write", "split", "setup-only"),
                         default="mixed", help="timed workload, or setup-only to provision for attach")
    existing.add_argument("--model-uuids", nargs="+", required=True, help="explicit existing workload model UUIDs")
    existing.add_argument("--clients-per-model", type=bounded(1, 16), nargs="+", default=[1],
                          help="ordered reader concurrency levels per model")
    existing.add_argument("--rounds", type=bounded(1, 50), default=10, help="reads per client per phase")
    existing.add_argument("--writes-per-second", type=write_rate, default=1.0,
                          help="maximum rate per source writer (default 1; 0 disables all writers)")
    existing.add_argument("--recovery-timeout", type=bounded(0, 300), default=0, metavar="SECONDS",
                          help="retry locked config calls and wait for confirmed locked hooks "
                               "within this limit (default 0, disabled)")
    clean.add_argument("results", type=Path)
    clean.add_argument("--yes", action="store_true", required=True, help="confirm normal destruction")
    clean.add_argument("--destroy-timeout", type=bounded(1, 1800), default=900, metavar="SECONDS")
    report.add_argument("results", type=Path)
    args = parser.parse_args()
    try:
        {"run": run, "attach": attach, "cleanup": cleanup, "summary": summary}[args.action](args)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"juju-scale: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
