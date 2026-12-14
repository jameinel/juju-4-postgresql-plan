#!/usr/bin/env python3
"""Destroy only the workload models recorded in a scale manifest."""

import argparse
from pathlib import Path

from scale_common import fail_main, load_manifest, make_pilot, verify_controller


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--yes", action="store_true", required=True,
                        help="confirm normal destruction of the recorded models")
    args = parser.parse_args()
    data = load_manifest(args.manifest)
    pilot = make_pilot(data, data["setup_output"])
    verify_controller(pilot, data)
    for model in data["models"]:
        inventory = pilot.inventory()
        name, model_id = model["name"], model["uuid"]
        by_name = [entry for entry in inventory.values() if entry["short-name"] == name]
        if not model_id:
            if by_name:
                raise RuntimeError(f"{name} exists without a recorded UUID; inspect manually")
            continue
        entry = inventory.get(model_id)
        if not entry:
            if by_name:
                raise RuntimeError(f"{name} exists with a different UUID; inspect manually")
            print(f"{name}: already absent", flush=True)
            continue
        if entry["short-name"] != name or entry["is-controller"] is not False:
            raise RuntimeError(f"{name}: UUID/name mismatch or controller model; not touching it")
        pilot.measure("teardown", name, "destroy-model", "", pilot.cli,
                      "destroy-model", pilot.target(model_id), "--no-prompt",
                      timeout=pilot.args.destroy_timeout)
        if model_id in pilot.inventory():
            raise RuntimeError(f"{name}: model still appears in controller inventory")
        print(f"{name}: removed", flush=True)


if __name__ == "__main__":
    fail_main(main)
