#!/usr/bin/env python3
"""Create a paired scale workload and record its identities in a manifest."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import uuid

from scale_common import ManifestWriter, fail_main, legacy, make_pilot, save_manifest, shape


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--juju", required=True, help="path to the matching Juju client")
    parser.add_argument("--controller", required=True, help="existing disposable LXD controller")
    parser.add_argument("--models", type=legacy.bounded(1, 16), required=True)
    parser.add_argument("--pairs-per-model", type=legacy.bounded(1, 4), required=True)
    parser.add_argument("--setup-workers", type=legacy.bounded(1, 4), default=4)
    parser.add_argument("--manifest", type=Path, required=True, help="new manifest file")
    parser.add_argument("--revision", help="source revision of the Juju build, for the record")
    args = parser.parse_args()
    if args.models * args.pairs_per_model > 16:
        raise ValueError("at most 16 pairs are supported")
    path = args.manifest.absolute()
    if path.exists():
        raise ValueError(f"manifest already exists: {path}")
    output = Path(tempfile.mkdtemp(prefix="scale-setup-", dir=path.parent)).resolve()
    run_id = uuid.uuid4()
    data = {
        "version": 1, "id": str(run_id), "juju": args.juju,
        "controller": args.controller, "controller_uuid": None,
        "revision": args.revision, "pairs_per_model": args.pairs_per_model,
        "base": legacy.BASE, "channel": legacy.CHANNEL,
        "source_revision": legacy.SOURCE_REVISION, "sink_revision": legacy.SINK_REVISION,
        "setup_output": str(output), "complete": False,
        "models": [{"name": name, "uuid": None}
                   for name in legacy.model_names(run_id, args.models)],
    }
    pilot = make_pilot(data, output)
    data["controller_uuid"] = pilot.controller()["uuid"]
    inventory = pilot.inventory()
    if set(m["name"] for m in data["models"]) & {m["short-name"] for m in inventory.values()}:
        raise RuntimeError("a proposed model name already exists")
    # Reserve the name before creating models; never overwrite another run.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
    print(f"Manifest: {path}\nSetup output: {output}", flush=True)
    writer = ManifestWriter(path, data)
    workload = shape(data)

    def setup_model(name):
        def command(operation, label, *command_args):
            return pilot.measure("setup", name, operation, label, pilot.cli, *command_args)

        command("add-model", "", "add-model", "-c", args.controller, "--no-switch", name)
        info, = json.loads(pilot.cli("show-model", pilot.target(name), "--format=json")).values()
        if (info["short-name"] != name or info["controller-uuid"] != data["controller_uuid"]
                or info["is-controller"]):
            raise RuntimeError("new model identity did not match the manifest")
        model_id = str(uuid.UUID(info["model-uuid"]))
        writer.model_created(name, model_id)
        if info.get("type") != "lxd":
            raise RuntimeError(f"expected an LXD model, found {info.get('type')!r}")
        target = pilot.target(model_id)
        quantity = ("-n", str(len(workload.machines))) if len(workload.machines) > 1 else ()
        command("add-machine", "", "add-machine", "-m", target,
                "--base", legacy.BASE, "--constraints", "virt-type=container", *quantity)
        pilot.measure("setup", name, "wait-machine", "", pilot.converge, name, target, workload)
        for app, (machine, count) in workload.placements.items():
            source = app not in workload.sink_sources
            charm = "dummy-source" if source else "dummy-sink"
            revision = legacy.SOURCE_REVISION if source else legacy.SINK_REVISION
            config = ["--config", f"token={legacy.BOOT_TOKEN}"] if source else []
            command("deploy", app, "deploy", "-m", target, f"ch:juju-qa-{charm}", app,
                    "--base", legacy.BASE, "--channel", legacy.CHANNEL, "--revision",
                    str(revision), "-n", str(count), "--to", machine, *config)
        for sink, source in workload.sink_sources.items():
            command("integrate", sink, "integrate", "-m", target, f"{source}:sink", f"{sink}:source")
        pilot.measure("setup", name, "wait-token", legacy.BOOT_TOKEN, pilot.converge,
                      name, target, workload, dict.fromkeys(workload.sources, legacy.BOOT_TOKEN))

    pilot.phase("setup", [m["name"] for m in data["models"]],
                min(args.models, args.setup_workers), setup_model)
    data["complete"] = True
    save_manifest(path, data)
    print("Setup complete; retain the manifest for workloads and cleanup.")


if __name__ == "__main__":
    fail_main(main)
