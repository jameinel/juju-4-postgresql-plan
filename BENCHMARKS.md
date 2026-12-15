# Comparative testing milestone

Status: exploratory single- and three-controller comparisons have been
run; the formal D38 workload and acceptance thresholds remain open.
See [Stage 10](stages/10-ha.md) and the
[public CSV archive](benchmarks/README.md) for results and limitations.
Read when planning or running Stage 9 comparisons. This is a PoC comparison
of Juju implementations and deployments, not an isolated database-engine
benchmark (D38).

## Cases

| Case | Build | Purpose |
|---|---|---|
| Upstream | Stock Juju at a pinned upstream revision | Baseline before or after upstream fixes land. |
| PoC dqlite | PoC source revision, default backend | Identify effects of shared portability changes versus upstream. |
| PoC PostgreSQL | Same PoC source revision, PostgreSQL selected | Compare backend implementations with shared Juju code controlled. |

Record all revisions, build options and agent binaries. Upstream fixes
will shrink the difference between stock and PoC dqlite; never silently
change the baseline within a comparison. A reference snap is useful only
with its exact revision/version and differing build conditions recorded.

## Order and correctness gate

Start with single-controller deployments; Juju controller HA follows in
Stage 10 (D39). Before calling the PoC functional:

- Stage 8 runtime integration and namespace lifecycle must work.
- Stage 9's end-to-end correctness scenario must pass, including normal
  model creation and completed teardown.
- The dedicated cross-model secrets fix and its multi-unit regression
  tests must be complete (D40), not hidden by avoiding that workload.
- Required failures must be resolved or explicitly scoped out by the
  user. PostgreSQL model import/export is deferred; do not include it in
  the initial workload. Upstream import/export compatibility still matters
  for shared fixes.

Passing unit tests alone does not establish a functioning controller.
Do not compare timings from runs that fail correctness checks.

## Experiment contract to agree before execution

Choose one bounded workload first. Record:

- Operation, data shape/scale, concurrency and observable completion.
- Controller and database CPU, memory, storage, topology and network
  latency. External PostgreSQL consumes resources outside the controller;
  include them rather than comparing controller usage alone.
- Charm/channel/revision and any other workload artifacts.
- PostgreSQL version/configuration, connection limits, isolation and TLS
  mode; the corresponding dqlite settings.
- Warm-up, repetitions, run order, reset/cleanup and timeout policy.
- Metrics and collection method: candidate metrics are elapsed time,
  throughput, latency distribution, errors/retries and resource use.

Keep functional acceptance separate from performance observations. Do not
invent a PostgreSQL speedup target or optimise implementations to meet one.
Run cases without competing test loads. Report material deployment
asymmetries and uncertainty rather than attributing all differences to the
engine.

## Related-charm pilot

### Reproducible paired workload

The [paired scale scripts](scripts/README.md) provide separate setup, workload
and cleanup commands for 4x4 and 16x1 layouts. The paired 16x1 workload differs
from the historical dense split test below. These scripts have not yet been
validated against a live controller.

### Historical harness

[`scripts/juju-scale.py`](scripts/juju-scale.py) takes an already-bootstrapped
disposable LXD controller and an explicit matching client. It does not
bootstrap, enable HA, provision PostgreSQL, or destroy controllers. It
pins `juju-qa-dummy-source` revision 6 and `juju-qa-dummy-sink` revision 7
on `latest/stable`, Ubuntu 22.04. Each model gets one LXD container and
one source unit. Juju places all sinks on machine `0` in that model.

| Layout | Default per model | What changes at equal unit and machine counts |
|---|---|---|
| `dense` | 1 source, 1 three-unit sink app | 2 app leaders, 1 relation |
| `wide` | 1 source, 3 one-unit sink apps | 4 app leaders, 3 relations |

This contrast changes leadership and relation work together, not just
leadership. In each load level, one worker at a time owns a given model.
It repeatedly writes a distinct source token and reads model status,
without waiting after each write. The next level starts only after
every unit is active and idle, every app has a leader, and every sink
reports the previous level's final token. Intermediate updates may
coalesce. These are local relations, not the D54 cross-model secrets
correctness scenario.

Start at two models and four units per model with 1 and 2 clients. Run
each layout on its own fresh set of models. For an exploratory follow-up,
compare two models with four units each against four models with two units
each (`--models 4 --sinks 1 --clients 1 2 4`, use `dense`). Compare the
common client levels first: the second shape also doubles machine agents.
Only increase to eight models if host and database measurements leave
headroom. This parameterization does not test many clients contending on
the *same* model.

For the first run, start with a single controller VM sized around
4 vCPU/8 GiB for **each** backend. LXD bootstrap accepts
`--bootstrap-constraints 'virt-type=virtual-machine cores=4 mem=8G'`;
use the private PostgreSQL config from [Stage 9](stages/09-bootstrap.md)
when applicable. Time bootstrap separately when preparing fresh controllers;
the workload harness starts after bootstrap. Keep image/agent cache state
consistent, and do not run
comparison cases concurrently. PostgreSQL needs exclusive use of its
server for benchmark runs (N19). Sample host memory and active swap I/O
with `vmstat 5` and disk latency with `iostat -xz 5`; monitor the controller
VM and PostgreSQL host as well, including database connections and lock
waits. Treat this sizing as a starting point, not capacity proof. Stop
and reduce scale if sustained swapping or host contention makes the
comparison unreliable.

Run with the exact source revision and binaries chosen for the pilot.
The backend label is operator metadata, not backend detection. Verify
the running agent and backend separately before comparing results.

```bash
python3 scripts/juju-scale.py run \
  --juju "$JUJU_BIN" --controller "$CONTROLLER" \
  --case poc-dqlite --revision "$REVISION" \
  --layout dense --models 2 --sinks 3 --clients 1 2
```

Set `RESULTS` to the printed directory. Preserve the complete results
outside the checkout and keep them private; the allowlisted CSV archive is
described in [benchmarks/README.md](benchmarks/README.md). After inspecting
the target and results, explicitly
time normal teardown. It only targets recorded model UUIDs on the same
controller UUID. If an interrupted creation left a model without a
recorded UUID, identify it manually rather than using a name-based cleanup.

```bash
python3 scripts/juju-scale.py cleanup \
  --juju "$JUJU_BIN" --controller "$CONTROLLER" --yes "$RESULTS"
python3 scripts/juju-scale.py summary "$RESULTS"
```

`operations.csv` records command and convergence times; `phases.csv`
records wall time and outcome (including failures) per setup, load,
settle, and teardown phase. `run.json` describes the run, and the final or
failed convergence status is saved per model. The teardown command waits
for Juju's normal destruction and checks controller inventory; it does not
inspect PostgreSQL schemas. For a successful load phase, divide
`2 * models * rounds` by phase wall seconds for aggregate operations/s.
CLI measurements include process startup, authentication/API traffic and
response handling, not just database latency; convergence is measured at
five-second polling resolution. Small-sample percentiles are diagnostic.
Keep setup/teardown timings even from pilot runs, but do not fold them into
steady-state throughput or compare a failing run as a performance result.

The [raw benchmark archive](benchmarks/README.md) preserves the timing
CSVs and an allowlisted run-settings index in this repository.

For steady-state variation on one deployed set of models, use
`--trials 5 --trial-delay 60` with five client levels. Each sweep rotates
the initial `--clients` order by one position, so each level appears in
each position once. The pause and token settling are outside timed load.
For each client level, calculate one throughput sample per successful
sweep, then report the arithmetic mean, sample standard deviation, and
sample count. These samples do not measure variation across fresh
deployments.

For the [Stage 10 controller-scaling comparison](stages/10-ha.md),
use `--workload split` to run separate `status` and `config` phases on
the same models. Each phase executes `models * rounds` CLI commands;
divide the successful command count by phase wall time. The order of
read versus write alternates, and every write phase settles before the
next timed phase. The default `--workload mixed` retains config/status
pairs and the original phase names.

For the formal D38 comparison, repeat with `poc-postgresql` at the same
PoC revision and with `upstream` at its pinned stock revision. Record
the VM, LXD image/storage, agent build and external PostgreSQL settings
alongside the results. After a successful pilot, alternate backend and
client-level order over at least three measured repetitions per shape to
separate effects of warm-up and order. The official workload and acceptance
thresholds are not yet fixed. An exploratory three-controller comparison
has also reused this workload before full Stage 10 HA acceptance. Measure
per-controller activity instead of assuming models or client connections
distribute evenly across the controllers, and report acceptance separately
from performance.

## Contention on existing models

Use `attach` to vary simultaneous readers **within** a model. Select the
existing benchmark models explicitly by UUID, using the `.uuid` receipts
from their original `run`. The harness verifies their controller,
benchmark charm revisions, and current token convergence before running.
It does not provision or tear down models, and `cleanup` rejects attach
results.

```bash
python3 scripts/juju-scale.py attach \
  --juju "$JUJU_BIN" --controller "$CONTROLLER" \
  --case poc-postgresql --revision "$REVISION" \
  --model-uuids "$MODEL_A_UUID" "$MODEL_B_UUID" \
  --clients-per-model 1 4 8 --rounds 30 \
  --writes-per-second 1 --output-parent "$RESULTS_PARENT"
```

In this example, the phases run 2, 8, and 16 concurrent `status` readers
respectively, with one additional writer per model. The rate is a maximum
per writer, not a guarantee: a slow config call can lower the achieved
rate. Set it to `0` for read-only measurements. Writers change the
dummy-source token and leave the final value in place. Do not run
overlapping benchmarks against the same models.

For an exploratory run that includes recovery costs, add
`--recovery-timeout 90`. This retries a `config` command only when its
error contains `database is locked`. A unit hook error is tolerated only
when its current status and the latest relevant error in its workload
container's unit log confirm that same lock error. This check uses
`lxc exec` and requires access to the local LXD daemon. Other or
unconfirmed errors still stop the run.
Retries and recovery waits count in operation times. Read phase timing
ends with the last read, so any remaining writer recovery is part of the
excluded writer drain. `recoveries.csv` records lock retries and observed
hook errors; concurrent readers can record the same unit error more than
once.
All final tokens must still converge. Report recovered errors alongside
the results, separately from a clean run.

Read throughput is `models × clients per model × rounds / phase seconds`.
`phases.csv` counts only readers in `workers` and times reads through the
last reader, excluding any in-flight write's drain and the final-token
check. `operations.csv` logs `status` and churn `config` calls separately;
a final write can complete after the read window. This workload is not
the original split-read baseline, which runs no churn during reads.

### Independent hook streams in the same model

Use the paired layout to give each source/sink pair its own Jammy LXD
container and machine-local hook lock. Four models with four pairs each
use 16 containers and 32 units. Setup and load run separately so changes
to the database pool limit can reuse exactly the same deployment.

```bash
python3 scripts/juju-scale.py run \
  --juju "$JUJU_BIN" --controller "$CONTROLLER" \
  --case poc-postgresql --revision "$REVISION" \
  --models 4 --layout paired --pairs-per-model 4 \
  --setup-workers 4 --workload setup-only --output-parent "$RESULTS_PARENT"

# Set SETUP_RESULTS to the Results directory printed above.
mapfile -t model_uuids < <(cat "$SETUP_RESULTS"/*.uuid)
python3 scripts/juju-scale.py attach \
  --juju "$JUJU_BIN" --controller "$CONTROLLER" \
  --case poc-postgresql --revision "$REVISION" \
  --model-uuids "${model_uuids[@]}" --layout paired --pairs-per-model 4 \
  --clients-per-model 4 --rounds 30 --trials 5 --trial-delay 60 \
  --writes-per-second 1 --output-parent "$RESULTS_PARENT"
```

This runs 16 readers and 16 writers. `--writes-per-second` is per
source writer: `1` targets four config calls per second per model in
this layout, and `0` disables churn. Attach checks pair placement, the
exact relations, and token convergence. Each writer updates only its
source, and the final check waits for each pair's own token. Config
labels in `operations.csv` identify the source as `app=token`. Use the
original setup results, not the attach results, for eventual cleanup.

### Deferred: bounded hook-feedback workload

Broken out as the `dummy-load` test charm (`juju-qa-dummy-load`); see the
[branch record](upstream/4.1-dummy-load-charm/status.md) for the agreed
behavior and validation. The charm implements the ring, countdown,
deadline and halt design below with relation or secret transport. The
pool-limit comparison remains to be run.

Investigate reusing the earlier load charm or writing one charm with
separate input and output endpoints. Deploy it as single-unit
applications and wire output to input with explicit relations. A ring
such as `A -> B -> C -> A` gives each update one intended consumer;
additional links let a test vary fan-out or fan-in deliberately.
A logical ring within one peer relation only limits which unit forwards
the update: all other peers still receive hooks. Use that topology
separately when peer broadcast load is what the test should measure.

The charm stays idle by default. A start action on the first application
would seed a run ID, a countdown, and a shared absolute deadline. An
input hook would forward each valid step at most once, decrementing the
countdown. A stop action should prevent further forwarding for that run
once observed; it cannot cancel a hook already in flight. The countdown
and deadline must stop the workload even if the stop signal is delayed.
First verify automatic quiescence and manual stop on a disposable model.
Count actual hook executions separately from forwarded steps, then
compare controller load, hook throughput, and time to quiescence under
different pool limits.

## Open questions for the formal comparison

- Does the pilot isolate the bottleneck, or is a separate lifecycle,
  same-model contention, or targeted state/query workload needed?
- What scale, repetitions and instrumentation are affordable on this host?

Measure PostgreSQL TLS overhead as a separate matched comparison after the
plain baseline. See the [Stage 10 TLS experiment](stages/10-ha.md#postgresql-tls-overhead)
for the workload, controls, and verification.

These questions do not block documenting fixes or completing runtime
integration. Settle them before dispatching the formal comparison.

## Deferred Juju 3.6 / MongoDB comparison

Run the same 16-model split benchmark on a pinned stock Juju 3.6 build
with its bundled MongoDB: one Juju controller in the first arm, and three
HA Juju controllers in the second. This is a separate cross-version
reference, not a replacement for the stock Juju 4 comparison above.
Do not repurpose the existing PostgreSQL hosting controller.

Use the dense layout (one source and three sink units per model), the
same Jammy workload image and charm revisions where supported,
four setup workers, and five rotated sweeps at 1, 2, 4, 8, and 16 clients.
Keep 30 calls per model per phase and the 60-second inter-sweep pause.
Check the 3.6 CLI and charm compatibility with a small pilot first.
Verify controller health and record MongoDB member roles, replica-set
configuration, and write concern before load. Report `status` and
`config` rates and latencies, final-token convergence, setup, and
teardown separately. No fault injection is part of this comparison.
