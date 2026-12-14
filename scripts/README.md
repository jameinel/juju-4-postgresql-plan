# Paired scale benchmark

The `scale-setup.py`, `scale-workload.py`, and `scale-cleanup.py` commands
create, measure, and remove disposable workload models. They reuse deployment
and convergence checks from `juju-scale.py`.

The controller must already exist and use LXD. Prepare and record the Juju
client and agents, controller topology, database, and host resources
separately. The scripts do not bootstrap or destroy the controller. Do not
overlap runs on the same models.

Run the examples from the repository root. Use a Juju client compatible
with the controller and the commands used by the scripts; their builds need
not match. The examples use the controller name `my-controller`; replace it
with a disposable LXD controller. The default client is `juju` on PATH; use
`--juju` to select another executable.

Optionally add `--revision` followed by the controller agents' Juju source
commit. Run `git rev-parse HEAD` in the source checkout used to build them.
The script records the value as metadata; it does not verify the running build.

## Setup

For four models with four pairs each:

```bash
python3 scripts/scale-setup.py \
  --controller my-controller \
  --models 4 --pairs-per-model 4 --manifest 4x4.json
```

For 16 models with one pair each:

```bash
python3 scripts/scale-setup.py \
  --controller my-controller \
  --models 16 --pairs-per-model 1 --manifest 16x1.json
```

Each pair is a source and sink on its own Ubuntu 22.04 container. The source
and sink charm revisions are pinned to 6 and 7 respectively. `--setup-workers`
controls parallel model setup and defaults to four. Choose the scale for the
available resources; larger deployments can exhaust host or controller
capacity or hit command and readiness timeouts.

Keep the manifest and the printed setup output directory for later measurements
and cleanup. They are private and may contain environment details; review them
before sharing.

## Workload

Run the same load against either manifest; for example:

```bash
python3 scripts/scale-workload.py --manifest 4x4.json \
  --readers 16 --writers 16 --write-rate 1 \
  --duration 60 --trials 5 --trial-delay 60
```

Readers issue `juju status`; writers change source configuration. Both counts
are independent totals: readers are spread across models, writers across
pairs, with at most one writer per pair. For example, `--readers 8` on 16
models selects eight models for reading; writers can still cover all pairs.
The results record the exact allocation.

`--write-rate` is a maximum calls/s **per writer**: use `1` for the
previous 4x4 pacing, `max` for unpaced writes, or `--writers 0 --write-rate 0`
for read-only load. `--duration` sets a shared measurement window in seconds
(default: 60). Both readers and writers stop starting new calls at the
deadline, then in-flight calls drain and all final tokens must converge.
A faster reader completes more calls without shortening the write workload.

The printed results directory contains `run.json`, per-operation and phase
CSVs, and per-trial `summary.csv`. Read and write throughput divide in-window
completions by the configured duration. The summary also reports counts and
latency percentiles including drained calls. Neither throughput nor call
latency includes token convergence. Failures are not successful benchmark
results. The results may contain environment details; review them before
sharing.

The 16x1 paired workload is **not** the historical 16-model dense split test.
It changes model count and model size together and does not isolate either
effect. Earlier paired results used a fixed number of reads per trial, so
their write load ran for longer when reads were slower. Use the same
duration for all arms of a new comparison.

## Cleanup

After inspecting the target and results, explicitly destroy the recorded
workload models:

```bash
python3 scripts/scale-cleanup.py --manifest 4x4.json --yes
```

Setup records each UUID before deploying its model; an interrupted model
creation can leave a model whose UUID was not recorded. Cleanup refuses to
delete such a model by name: inspect it manually. Cleanup also checks the
controller UUID and model UUID/name before normal destruction.
