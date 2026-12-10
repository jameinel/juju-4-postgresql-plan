# Stock Juju 4.1 reproducer: stale model workers after dqlite HA teardown

**Outcome:** reproduced on stock 4.1 with one model and one charm unit.
The [stock trial record](../upstream/4.1-dqlite-ha-teardown/status.md)
records the actual procedure and evidence; the report was published as
[juju/juju#24100](https://github.com/juju/juju/issues/24100).
The original handoff follows.

## Assignment

Determine whether **unmodified Juju 4.1** keeps retrying workers for
destroyed models on a three-controller LXD/dqlite cluster. The first
test is ordinary model teardown on a fresh HA cluster **with no
controller fault or restart**. This is a correctness reproducer, not a
performance comparison. Do not edit Juju, submit the draft issue, or
change the existing benchmark deployments.

The [PoC specimen](dqlite-ha-rejoin.md#retained-teardown-specimen-1847-utc)
is `bench-dqlite`. Preserve it, `bench-pg`, and both PostgreSQL hosting
models. The PoC's `controller/1` also showed `lost` after a prior
failover; that is a separate observation, not the criterion for this
test. The earlier [stock 4.1 run](stock-41-machine-agent-login.md) was
single-controller and tested a provisioning problem, so it is not an
HA teardown control.

## Stock setup

1. Coordinate a host window with no concurrent benchmark. Check
   `MemAvailable`, swap I/O, and LXD pool space before reserving three
   additional VMs. Prefer a separate LXD host if the existing
   benchmark host cannot fit them. Do not stop or resize anything
   already running to make room.
2. Use a clean stock checkout at
   `11bc591cad40ddbaba5e41cf28c0cdd2f4d517ce` from `juju/juju`'s `4.1`
   branch, the stock revision already validated for LXD on this host.
   Record the exact source SHA, CLI and agent versions and hashes, charm
   revision, image, LXD version, VM sizing, and cache/proxy conditions.
   If a newer stock revision is needed, pin and report it separately.
   Build in that checkout using its own instructions. Keep the matching
   client and agent together in a private `GOBIN`; do not use or replace
   the PoC binaries. Do not supply PostgreSQL configuration or change
   `GO_DQLITE_MULTITHREAD`.
3. Use normal Juju client state and a previously unused name such as
   `stock41-dqlite-ha-repro`. Take note of the controller UUID and
   exact VM names. Bootstrap one Ubuntu 24.04 controller VM with 4 vCPU,
   8 GiB RAM and a 12 GiB root disk, then add two controller units.

Example from a stock checkout, after choosing private `GOBIN` and
`OUT` directories and confirming the controller name is unused:

```bash
export GOBIN
make go-install
export PATH="$GOBIN:$PATH"
JUJU="$GOBIN/juju"
CTRL=stock41-dqlite-ha-repro
"$JUJU" bootstrap localhost "$CTRL" --bootstrap-base ubuntu@24.04 \
  --bootstrap-constraints 'virt-type=virtual-machine cores=4 mem=8G root-disk=12G' \
  --no-switch
"$JUJU" add-unit -m "$CTRL:controller" controller -n 2
"$JUJU" status -m "$CTRL:controller"
```

Verify three distinct matched VMs, all units `active`/`idle`, three
advertised APIs, dqlite Raft membership, and the actual running agent
hash on every VM. If local charm selection is needed, use a matching
stock controller charm, not a PostgreSQL-enabled PoC charm. Record
any deviation rather than silently changing the control.

## Trial A: normal teardown on fresh HA

From `../planning`, use the current `scripts/juju-scale.py` with
`--workload split`. The saved PoC reference is under Stage 10,
`bench-dqlite-3-8-wujmVw/`. Match its eight models, one Ubuntu 22.04
workload container per model, four co-located units, charm revisions
6 and 7, and serial setup. The first stock attempt can use fewer
sweeps to isolate lifecycle behavior. If clean, run the full matching
workload before reporting a non-reproduction.

```bash
python3 scripts/juju-scale.py run \
  --juju "$JUJU" --controller "$CTRL" --case upstream \
  --revision 11bc591cad40ddbaba5e41cf28c0cdd2f4d517ce \
  --layout dense --models 8 --sinks 3 --setup-workers 1 \
  --workload split --clients 8 4 2 1 --rounds 30 \
  --trials 1 --output-parent "$OUT"
```

For the full match use `--trials 5 --trial-delay 60`. Set `RESULTS`
to the printed private run directory. Before teardown, save the
receipt-to-instance mapping, inventory, controller status and each
VM's machine-agent dependency report. Confirm the final write
converged and that the cluster was healthy. Then:

```bash
python3 scripts/juju-scale.py cleanup \
  --juju "$JUJU" --controller "$CTRL" --yes "$RESULTS"
"$JUJU" models -c "$CTRL" --format=json
"$JUJU" status -m "$CTRL:controller"
```

The cleanup command destroys only models in the receipt on the same
controller UUID, serially and without `--force`. Verify the LXD
instances are gone too. Capture each node's machine and unit logs,
service journal and fresh dependency report immediately and again at
least five minutes later; the PoC retry interval was about two
minutes. For each controller machine ID, run
`juju-introspect --agent=machine-<id> depengine` **inside that VM**.
Look under `model-worker-manager` for the receipt UUIDs and compare
the `charm-revisioner` state and `start-count` between samples. Record
Raft leadership and UTC timestamps. Keep raw logs private; do not
export credentials, agent configs, or proxy settings.

**Positive:** a known deleted workload UUID is absent from inventory
and its instance is gone, but remains in a controller's model worker
report and demonstrably retries after teardown (rising start count or
UUID-attributed retry logs). Repeated `no such table: model` plus an
independently matched stale UUID is useful corroboration. A single
transient error, an unidentified error line, or `active`/`idle`
controller status alone does not establish a match. If positive, leave
the stock specimen untouched and hand back the sanitized evidence.

**Negative:** record the attempted revision, exact workload, whether
all models really converged and were removed, each node's sampled
state, and the observation duration. A provisioning or APT stall is
an incomplete attempt, not a negative result. One clean run does not
rule out an intermittent bug; repeat on a fresh stock HA deployment
if capacity and the coordinator permit. Don't introduce a fault into
the only clean control.

## Only if Trial A does not reproduce

With coordinator approval, use a separate disposable stock HA cluster
to test the PoC's earlier history. Stop and restart only one verified
stock controller VM with a bounded restore procedure. While all
workload models remain present, check whether a replacement controller
unit reports `lost` despite accepting API traffic or running hooks.
Capture that separately, then re-establish and verify three healthy
units before doing a normal model teardown. Record whether stale
workers occur only after a prior fault. Never restart or reprovision
a positive specimen just to proceed to the next arm.

## Handoff result

Return **reproduced**, **not reproduced under the tested conditions**,
or **incomplete**, with exact stock revision, trial counts, timestamps,
receipt UUIDs matched to workers, and sanitized excerpts. If positive,
trace the activated-model watcher and terminal model lookup in
`internal/worker/modelworkermanager/modelworkermanager.go` before
assuming a cause. Report the `lost` unit separately if it occurs.
Leave GitHub publication to the coordinator.
