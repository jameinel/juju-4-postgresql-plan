"""Shared identity and Juju helpers for the scale benchmark commands."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import uuid
from argparse import Namespace


# Reuse the established deployment, status and convergence checks without
# changing the historical benchmark command or its measurements.
spec = importlib.util.spec_from_file_location(
    "juju_scale_legacy", Path(__file__).with_name("juju-scale.py")
)
legacy = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = legacy
spec.loader.exec_module(legacy)


def save_manifest(path, data):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix=".scale-manifest-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_manifest(path):
    with open(path) as stream:
        data = json.load(stream)
    if data["version"] != 1:
        raise ValueError("unsupported manifest version")
    if (data["base"], data["channel"], data["source_revision"], data["sink_revision"]) != (
            legacy.BASE, legacy.CHANNEL, legacy.SOURCE_REVISION, legacy.SINK_REVISION):
        raise ValueError("manifest charm or base settings differ from the benchmark helpers")
    uuid.UUID(data["id"])
    uuid.UUID(data["controller_uuid"])
    if not 1 <= data["pairs_per_model"] <= 4 or not 1 <= len(data["models"]) <= 16:
        raise ValueError("invalid manifest shape")
    if len(data["models"]) * data["pairs_per_model"] > 16:
        raise ValueError("manifest exceeds the 16-pair limit")
    names = legacy.model_names(uuid.UUID(data["id"]), len(data["models"]))
    if [model["name"] for model in data["models"]] != names:
        raise ValueError("manifest model names do not match its ID")
    ids = [str(uuid.UUID(model["uuid"])) for model in data["models"] if model["uuid"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate model UUID")
    return data


def make_pilot(data, output):
    args = Namespace(
        juju=data["juju"], controller=data["controller"],
        command_timeout=120, ready_timeout=900, destroy_timeout=900,
        recovery_timeout=0,
    )
    return legacy.Pilot(args, Path(output))


def shape(data):
    args = Namespace(layout="paired", pairs_per_model=data["pairs_per_model"], sinks=None)
    return legacy.workload_shape(args, len(data["models"]))


def verify_controller(pilot, data):
    if pilot.controller()["uuid"] != data["controller_uuid"]:
        raise ValueError("controller UUID differs from the manifest")


def allocate_readers(models, count):
    return [models[i % len(models)] for i in range(count)]


def allocate_writers(models, sources, count):
    # Interleave models before selecting additional pairs within a model.
    pairs = [(model, source) for source in sources for model in models]
    if count > len(pairs):
        raise ValueError(f"at most {len(pairs)} writers are available")
    return pairs[:count]


class ManifestWriter:
    def __init__(self, path, data):
        self.path = path
        self.data = data
        self.lock = threading.Lock()

    def model_created(self, name, model_uuid):
        with self.lock:
            model, = (m for m in self.data["models"] if m["name"] == name)
            model["uuid"] = model_uuid
            save_manifest(self.path, self.data)


def fail_main(main):
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        raise SystemExit(130)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"scale: {exc}", file=sys.stderr)
        raise SystemExit(1)
