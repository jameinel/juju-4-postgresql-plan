# Scripts

- [D54 scenario](#d54-scenario): one correctness run on a single controller.
- [Paired scale benchmark](#paired-scale-benchmark) and the
  [dummy-load benchmark](#agent-driven-dummy-load-benchmark): performance.

## D54 scenario

`d54.sh` runs the scoped D54 correctness scenario on an existing Juju 4.2
controller on the local LXD, with either backend. It deploys a cross-model
relation with two consuming units, then checks the relation token, secret
rotation with each unit's tracked revision, a controller restart, suspending,
resuming and revoking secret access, and unforced teardown. It is not a
benchmark.

```bash
export D54_OUT="$(mktemp -d)"
scripts/d54.sh my-controller all
```

It exits non-zero and prints `FAIL` at the first problem; a complete run ends
with `PASS my-controller all`. "The following task failed" errors during the
`recheck` phase are the expected denials.

| Variable | Use |
|---|---|
| `D54_OUT` | Required. A private directory, new for each run. It holds the secret URI and the state that later phases need. |
| `JUJU` | The client to run; default `juju` on PATH. It must match the controller. |
| `JUJU_DATA` | The client store that knows the controller. Teardown changes its selected model. |
| `D54_APT_PROXY` | Optional HTTP proxy URL for APT on the workload machines. |

Give a phase name instead of `all` to run one step: `setup`, `ready`,
`secrets`, `restart`, `recheck`, `teardown-apps`, `teardown-after-saas`
(finishes a teardown interrupted after the SaaS was removed) or
`destroy-models`. The script does not check which backend is in use, or
remove the controller. For both, see
[Stage 9](../stages/09-bootstrap.md#on-42).

## Paired scale benchmark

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

### Setup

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

### Workload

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

### Cleanup

After inspecting the target and results, explicitly destroy the recorded
workload models:

```bash
python3 scripts/scale-cleanup.py --manifest 4x4.json --yes
```

Setup records each UUID before deploying its model; an interrupted model
creation can leave a model whose UUID was not recorded. Cleanup refuses to
delete such a model by name: inspect it manually. Cleanup also checks the
controller UUID and model UUID/name before normal destruction.

## Agent-driven dummy-load benchmark

[`dummy-load.py`](dummy-load.py) implements the relation-ring portion of
the [controller scaling investigation](../investigations/dummy-load-controller-scaling.md).
It uses one local LXD Ubuntu 24.04 container per two-unit ring and pins
`juju-qa-dummy-load` to `latest/edge` revision 1. Use a disposable,
already-bootstrapped controller and a matching client. `--backend` and
`--revision` label results; verify the actual backend and running build
before comparing controllers.

```bash
python3 scripts/dummy-load.py setup --juju "$JUJU_BIN" \
  --controller "$CONTROLLER" --backend dqlite --revision "$REVISION" \
  --models 4 --rings-per-model 4 --manifest "$RESULTS_PARENT/dqlite-4x4.json"
```

For the matched PostgreSQL deployment, use `--backend postgresql` and
a separate manifest. Apply model-schema-only `ANALYZE` to the PostgreSQL
workload models after setup and before warm-up. Keep manifests in a private
directory. Do not run workloads concurrently on the shared host.

```bash
MANIFEST="$RESULTS_PARENT/dqlite-4x4.json"
python3 scripts/dummy-load.py run --manifest "$MANIFEST" --rings 0 --duration 610
python3 scripts/dummy-load.py run --manifest "$MANIFEST" --rings 4
python3 scripts/dummy-load.py run --manifest "$MANIFEST" --rings 4 \
  --placement concentrated
```

`--rings` selects the active rings, not the deployed total. By default the
command spreads them across models before activating additional rings in
the same model. `--placement concentrated` uses only one model, selected
by `--model-index` (one-based, default 1). The default warm-up and window
are 30 s and 60 s. Zero rings measures the idle fleet without seeding
actions. Rotate point order and repeat the runs for a comparison.

The results directory contains raw unit events and `run.json` with the
exact window, active rings, hops/s, pooled hop p50/p95, and hook counts.
An incomplete run is not a clean result. Collect controller RPC, database,
and host metrics separately over the recorded window; the script does not
issue any benchmark CLI calls during it. Keep raw results private.

### Sweep tooling gaps

In practice we reuse one fleet for an ordered sequence of ring counts,
then repeat or reverse points to investigate changes. `run` handles one
point; ad hoc wrappers currently coordinate the sequence, check controller
and backend health, sample per-controller RPCs and host pressure, enforce
stop conditions between windows, and aggregate results. These wrappers
are evidence that the benchmark tooling is incomplete, not part of the
documented CLI. Total RPCs include background traffic and do not alone
establish workload distribution.

Consider a supported sweep workflow that records the requested point order
and repetitions, validates the fleet and backend, collects synchronized
window telemetry, stops safely on guard or trial failures, and retains
per-point receipts. Setup also cannot extend an existing fleet or resume
a partial deployment: after a Charmhub error, completing the MongoDB fleet
required inspecting model identities and resuming it separately. Any
recovery must preserve UUID checks and never duplicate or destroy an
unidentified model. These are follow-up needs, not implemented behavior.

Clean up the workload models by manifest UUID; this retains the controller:

```bash
python3 scripts/dummy-load.py cleanup --manifest "$MANIFEST" --yes
```
