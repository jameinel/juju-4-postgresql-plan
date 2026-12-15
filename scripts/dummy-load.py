#!/usr/bin/env python3
"""Provision and measure independent dummy-load rings on a local LXD host."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
import uuid

from scale_common import (ManifestWriter, fail_main, legacy, make_pilot,
                          nonnegative_int, positive_int, save_manifest,
                          verify_controller)


CHARM = "juju-qa-dummy-load"
BASE = "ubuntu@24.04"
CHANNEL = "latest/edge"
CHARM_REVISION = 1
CONFIG = {"transport": "relation", "jitter": 0, "delay": 0,
          "payload-bytes": 0, "status-updates": "edges"}


def applications(index):
    return f"ring-n{index + 1}-a", f"ring-n{index + 1}-b"


def status(pilot, target):
    return json.loads(pilot.cli("status", "-m", target, "--format=json"))


def layout(current, count):
    """Check exact ring placement and relations; return LXD instances."""
    machines = current.get("machines", {})
    apps = current.get("applications", {})
    if set(machines) != {str(i) for i in range(count)}:
        return None
    if set(apps) != {app for i in range(count) for app in applications(i)}:
        return None
    instances = []
    for i in range(count):
        machine = machines[str(i)]
        if machine["juju-status"]["current"] != "started" or not machine.get("instance-id"):
            return None
        instances.append(machine["instance-id"])
        a, b = applications(i)
        for name, peer in ((a, b), (b, a)):
            app = apps[name]
            units = app.get("units", {})
            if (app.get("charm-name", app.get("charm")) != CHARM
                    or app.get("charm-rev") != CHARM_REVISION
                    or set(units) != {f"{name}/0"}):
                return None
            unit = units[f"{name}/0"]
            if (str(unit["machine"]) != str(i)
                    or unit["workload-status"]["current"] != "active"
                    or unit["juju-status"]["current"] != "idle"):
                return None
            relations = app.get("relations", {})
            if (set(relations) != {"in", "out"}
                    or any(len(items) != 1 or items[0]["interface"] != "dummy-load"
                           or items[0]["related-application"] != peer
                           for items in relations.values())):
                return None
    return instances


def wait_status(pilot, name, target, check):
    deadline = time.monotonic() + pilot.args.ready_timeout
    current = None
    while time.monotonic() < deadline and not pilot.stop.is_set():
        current = status(pilot, target)
        if result := check(current):
            return result
        if any(u.get("workload-status", {}).get("current") == "error"
               for app in current.get("applications", {}).values()
               for u in app.get("units", {}).values()):
            break
        pilot.stop.wait(3)
    if current is not None:
        save_manifest(pilot.output / f"{name}.status.json", current)
    raise RuntimeError(f"{name}: workload did not converge")


def setup(args, path):
    if path.exists():
        raise ValueError(f"manifest already exists: {path}")
    output = Path(tempfile.mkdtemp(prefix="dummy-setup-", dir=path.parent))
    run_id = uuid.uuid4()
    data = {
        "version": 1, "workload": CHARM, "id": str(run_id), "juju": args.juju,
        "controller": args.controller, "controller_uuid": None,
        "backend": args.backend, "revision": args.revision,
        "rings_per_model": args.rings_per_model,
        "charm_revision": CHARM_REVISION, "channel": CHANNEL, "base": BASE,
        "setup_output": str(output), "complete": False,
        "models": [{"name": name, "uuid": None}
                   for name in legacy.model_names(run_id, args.models)],
    }
    pilot = make_pilot(data, output)
    data["controller_uuid"] = pilot.controller()["uuid"]
    if {m["name"] for m in data["models"]} & {
            m["short-name"] for m in pilot.inventory().values()}:
        raise RuntimeError("a proposed model name already exists")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
    print(f"Manifest: {path}\nSetup output: {output}", flush=True)
    writer = ManifestWriter(path, data)

    def deploy(name):
        pilot.cli("add-model", "-c", args.controller, "--no-switch", name)
        model, = (m for m in pilot.inventory().values() if m["short-name"] == name)
        if model["is-controller"] is not False:
            raise RuntimeError(f"{name}: expected a workload model")
        writer.model_created(name, model["model-uuid"])
        target = pilot.target(model["model-uuid"])
        info, = json.loads(pilot.cli("show-model", target, "--format=json")).values()
        if info.get("type") != "lxd":
            raise RuntimeError(f"{name}: expected an LXD workload model")
        for _ in range(args.rings_per_model):
            pilot.cli("add-machine", "-m", target, "--base", BASE,
                      "--constraints", "virt-type=container")
        wait_status(pilot, name, target, lambda s: (
            len(s.get("machines", {})) == args.rings_per_model
            and all(m["juju-status"]["current"] == "started"
                    for m in s["machines"].values())))
        for i in range(args.rings_per_model):
            a, b = applications(i)
            for app in (a, b):
                pilot.cli("deploy", "-m", target, f"ch:{CHARM}", app, "--base", BASE,
                          "--channel", CHANNEL, "--revision", str(CHARM_REVISION),
                          "--to", str(i))
            for source, sink in ((a, b), (b, a)):
                pilot.cli("integrate", "-m", target, f"{source}:out", f"{sink}:in")
        return wait_status(pilot, name, target, lambda s: layout(s, args.rings_per_model))

    instances = {}

    def deploy_and_record(name):
        instances[name] = deploy(name)

    pilot.phase("setup", [m["name"] for m in data["models"]],
                min(args.models, args.setup_workers), deploy_and_record)
    for model in data["models"]:
        model["instances"] = instances[model["name"]]
    data["complete"] = True
    save_manifest(path, data)


def load(path):
    data = json.loads(path.read_text())
    if (data["version"], data["workload"], data["base"], data["channel"],
            data["charm_revision"]) != (1, CHARM, BASE, CHANNEL, CHARM_REVISION):
        raise ValueError("unsupported dummy-load manifest")
    uuid.UUID(data["controller_uuid"])
    models = data["models"]
    if not models or [m["name"] for m in models] != legacy.model_names(
            uuid.UUID(data["id"]), len(models)):
        raise ValueError("invalid dummy-load model names")
    ids = [uuid.UUID(m["uuid"]) for m in models if m["uuid"]]
    if len(ids) != len(set(ids)) or positive_int(data["rings_per_model"]) != data["rings_per_model"]:
        raise ValueError("invalid dummy-load manifest shape")
    return data


def model_entry(pilot, model):
    inventory = pilot.inventory()
    name, model_id = model["name"], model["uuid"]
    entry = inventory.get(model_id)
    if entry and (entry["is-controller"] is not False or entry["short-name"] != name):
        raise RuntimeError(f"{name}: model identity mismatch")
    if not entry and any(m["short-name"] == name for m in inventory.values()):
        raise RuntimeError(f"{name}: found an unrecorded UUID; inspect manually")
    return entry


def lxc(*args):
    try:
        result = subprocess.run(["lxc", *args], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"lxc {' '.join(args)} timed out") from exc
    if result.returncode:
        raise RuntimeError(f"lxc {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def action(pilot, target, app, name, **params):
    unit = f"{app}/0"
    for attempt in range(3):
        try:
            raw = pilot.cli("run", "-m", target, unit, name, "--wait", "30s", "--format=json",
                            *(f"{k}={v}" for k, v in params.items()), timeout=45)
            break
        except legacy.CommandError as exc:
            # Only retry a confirmed rollback while creating the action, not a
            # timeout or hook failure where the action may already have run.
            if (attempt == 2 or "adding action operation:" not in exc.output
                    or "commit unexpectedly resulted in rollback" not in exc.output):
                raise
            print(f"{target} {unit} {name}: action creation rolled back; retrying", flush=True)
            time.sleep(0.5 * (attempt + 1))
    task = json.loads(raw)[unit]
    if task["status"] != "completed":
        raise RuntimeError(f"{target} {unit} {name} failed: {task}")
    return task["results"]


def selected_rings(models, per_model, count, placement, model_index):
    if placement == "concentrated":
        candidates = [(models[model_index - 1], i) for i in range(per_model)]
    else:
        candidates = [(m, i) for i in range(per_model) for m in models]
    if count > len(candidates):
        raise ValueError(f"at most {len(candidates)} rings for this placement")
    return candidates[:count]


def across_models(task, assignments):
    by_model = {}
    for model, *params in assignments:
        by_model.setdefault(model["uuid"], []).append((model, *params))
    if not by_model:
        return

    # Concurrent action creation in one model can roll back in PostgreSQL.
    def submit(actions):
        errors = []
        for args in actions:
            try:
                task(*args)
            except (RuntimeError, OSError, ValueError, KeyError) as exc:
                errors.append(str(exc))
        return errors

    with ThreadPoolExecutor(max_workers=min(16, len(by_model))) as pool:
        errors = [error for group in pool.map(submit, by_model.values()) for error in group]
    if errors:
        raise RuntimeError("; ".join(errors))


def samples(path, run, start, end):
    first = None
    hops, hooks = [], {}
    with path.open() as stream:
        for row in stream:
            stamp, source, event, run_id, remaining, sent = row.rstrip("\n").split("\t")
            stamp = float(stamp)
            if start <= stamp < end and event == "dispatched":
                hooks[source] = hooks.get(source, 0) + 1
            if run_id != run or not run:
                continue
            if event in ("complete", "expired", "halted") and stamp < end:
                raise RuntimeError(f"{path.name}: {event} before measurement ended")
            if event == "received" and int(remaining) > 0:
                first = stamp if first is None else min(first, stamp)
                if start <= stamp < end:
                    latency = (stamp - float(sent)) * 1000
                    if not math.isfinite(latency) or latency < 0:
                        raise RuntimeError(f"{path.name}: invalid hop latency")
                    hops.append(latency)
    if run and (first is None or first >= start or not hops):
        raise RuntimeError(f"{path.name}: missing warm-up or in-window hops")
    return hops, hooks


def run(args, data, pilot):
    models = data["models"]
    if not data["complete"] or not all(m["uuid"] for m in models):
        raise ValueError("setup did not complete")
    if args.model_index > len(models):
        raise ValueError("model index is outside the manifest")
    if args.duration + args.warmup > 1800:
        raise ValueError("warm-up plus duration must not exceed 1800 seconds")
    per_model = data["rings_per_model"]
    rings = selected_rings(models, per_model, args.rings, args.placement, args.model_index)
    active = {(m["uuid"], i) for m, i in rings}
    local = {entry["name"]: entry for entry in json.loads(lxc("list", "local:", "--format=json"))}
    for model in models:
        if model_entry(pilot, model) is None:
            raise RuntimeError(f"{model['name']}: missing workload model")
        target = pilot.target(model["uuid"])
        current = status(pilot, target)
        if layout(current, per_model) != model["instances"]:
            raise RuntimeError(f"{model['name']}: workload shape or machine identities changed")
        for i, instance in enumerate(model["instances"]):
            entry = local.get(instance, {})
            if entry.get("type") != "container" or entry.get("status") != "Running":
                raise RuntimeError(f"{instance}: expected running local LXD container")
            for app in applications(i):
                config = json.loads(pilot.cli("config", "-m", target, app,
                                               "--format=json"))["settings"]
                if any(config[key]["value"] != value for key, value in CONFIG.items()):
                    raise RuntimeError(f"{model['name']} {app}: workload configuration changed")
                message = current["applications"][app]["units"][f"{app}/0"]["workload-status"]["message"]
                if not (message.startswith("ready (") or message.endswith(
                        (" complete", " halted", " expired"))):
                    raise RuntimeError(f"{model['name']} {app}: not quiescent: {message}")

    run_id = uuid.uuid4().hex
    window = {"id": run_id, "manifest_id": data["id"],
              "controller_uuid": data["controller_uuid"],
              "backend": data["backend"], "revision": data["revision"],
              "placement": args.placement, "duration_seconds": args.duration,
              "warmup_seconds": args.warmup if rings else 0,
              "rings": [{"model": m["uuid"], "index": i + 1} for m, i in rings],
              "status": "incomplete"}
    receipt = pilot.output / "run.json"
    save_manifest(receipt, window)
    timeout = args.duration + args.warmup + 180

    def begin(model, index):
        action(pilot, pilot.target(model["uuid"]), applications(index)[0],
               "begin", steps=100000, timeout=timeout, run=run_id)

    def halt(model, app):
        target = pilot.target(model["uuid"])
        action(pilot, target, app, "halt", run=run_id)

    def verify_halted(model, app):
        target = pilot.target(model["uuid"])
        report = action(pilot, target, app, "report", run=run_id)
        if report["run"] != run_id or report["state"] != "halted":
            raise RuntimeError(f"{target} {app}: did not halt {run_id}")

    try:
        across_models(begin, rings)
        if rings:
            time.sleep(args.warmup)
        start = time.time()
        end = start + args.duration
        window.update(start_epoch=start, end_epoch=end)
        save_manifest(receipt, window)
        time.sleep(max(0, end - time.time()))
    finally:
        drain_start = time.monotonic()
        try:
            across_models(halt, [(m, app) for m, i in rings for app in applications(i)])
        finally:
            window["drain_seconds"] = time.monotonic() - drain_start
            save_manifest(receipt, window)

    across_models(verify_halted, [(m, app) for m, i in rings for app in applications(i)])
    all_hops, all_hooks, per_ring = [], {}, []
    for model in models:
        for i, instance in enumerate(model["instances"]):
            ring_hops = []
            for app in applications(i):
                dest = pilot.output / f"{model['name']}-{app}.tsv"
                lxc("file", "pull", f"local:{instance}/var/lib/dummy-load/{app}-0/events.tsv",
                    str(dest))
                hops, hooks = samples(dest, run_id if (model["uuid"], i) in active else None,
                                      start, end)
                ring_hops.extend(hops)
                for source, count in hooks.items():
                    all_hooks[source] = all_hooks.get(source, 0) + count
            if (model["uuid"], i) in active:
                per_ring.append({"model": model["uuid"], "index": i + 1,
                                 "hops_per_second": len(ring_hops) / args.duration})
            all_hops.extend(ring_hops)
    all_hops.sort()
    window.update(status="ok", hops=len(all_hops), hops_per_second=len(all_hops) / args.duration,
                  per_ring=per_ring, hooks=all_hooks)
    for p in (50, 95):
        if all_hops:
            window[f"hop_p{p}_ms"] = all_hops[math.ceil(len(all_hops) * p / 100) - 1]
    save_manifest(receipt, window)
    print(f"{window['hops_per_second']:.2f} hops/s across {len(rings)} active rings")


def cleanup(data, pilot):
    for model in data["models"]:
        model_entry(pilot, model)
    for model in data["models"]:
        if model_entry(pilot, model):
            pilot.cli("destroy-model", pilot.target(model["uuid"]), "--no-prompt",
                      timeout=pilot.args.destroy_timeout)
            if model_entry(pilot, model):
                raise RuntimeError(f"{model['name']}: model still exists")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("setup", help="create workload models without bootstrapping")
    create.add_argument("--controller", required=True)
    create.add_argument("--juju", default="juju")
    create.add_argument("--backend", choices=("dqlite", "postgresql", "mongodb"), required=True)
    create.add_argument("--revision", required=True, help="running Juju source revision")
    create.add_argument("--models", type=positive_int, default=4)
    create.add_argument("--rings-per-model", type=positive_int, default=4)
    create.add_argument("--setup-workers", type=positive_int, default=2)
    measure = sub.add_parser("run", help="measure a retained fleet")
    measure.add_argument("--rings", type=nonnegative_int, required=True, help="0 for idle")
    measure.add_argument("--placement", choices=("spread", "concentrated"), default="spread")
    measure.add_argument("--model-index", type=positive_int, default=1)
    measure.add_argument("--warmup", type=positive_int, default=30)
    measure.add_argument("--duration", type=positive_int, default=60)
    remove = sub.add_parser("cleanup", help="destroy only recorded workload models")
    remove.add_argument("--yes", action="store_true", required=True)
    for command in (create, measure, remove):
        command.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    path = args.manifest.resolve()
    lock_path = path.with_name(f".{path.name}.lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd) as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f"{path}: another command is running for this manifest") from exc
        if args.command == "setup":
            setup(args, path)
            return
        data = load(path)
        output = Path(tempfile.mkdtemp(prefix=f"dummy-{args.command}-", dir=path.parent))
        print(f"Results: {output}", flush=True)
        pilot = make_pilot(data, output)
        verify_controller(pilot, data)
        if args.command == "run":
            run(args, data, pilot)
        else:
            cleanup(data, pilot)


if __name__ == "__main__":
    fail_main(main)
