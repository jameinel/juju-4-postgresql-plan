#!/usr/bin/env python3
"""Create a paired scale workload and record its identities in a manifest."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import uuid

from scale_common import (
    ManifestWriter, fail_main, legacy, make_pilot, positive_int, save_manifest, shape,
)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Each source/sink pair gets its own Ubuntu 22.04 container. Capacity depends
on the host and controller. Keep the manifest and printed setup directory
for later runs and cleanup. Setup does not bootstrap or destroy the controller.

Examples (from the repository root):
  python3 scripts/scale-setup.py --controller my-controller \\
    --models 4 --pairs-per-model 4 --manifest 4x4.json
  python3 scripts/scale-setup.py --controller my-controller \\
    --models 16 --pairs-per-model 1 --manifest 16x1.json

For reproducibility, optionally add --revision followed by the controller
agents' Juju source commit. Run "git rev-parse HEAD" in the source checkout
used to build them. The script records this value; it does not verify the
running build.

Next: run scale-workload.py with the manifest, then scale-cleanup.py.
See scripts/README.md for the full workflow and cleanup precautions.""",
    )
    parser.add_argument("--juju", default="juju",
                        help="Juju client executable or name on PATH (default: juju)")
    parser.add_argument("--controller", required=True,
                        help="existing disposable LXD controller name (see juju controllers)")
    parser.add_argument("--models", type=positive_int, required=True,
                        help="number of models")
    parser.add_argument("--pairs-per-model", type=positive_int, required=True,
                        help="source/sink pairs per model")
    parser.add_argument("--setup-workers", type=positive_int, default=4,
                        help="parallel model setups (default: 4)")
    parser.add_argument("--manifest", type=Path, required=True,
                        help="new manifest file; must not already exist")
    parser.add_argument("--revision", help="source revision of the Juju build, recorded as metadata")
    args = parser.parse_args()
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
