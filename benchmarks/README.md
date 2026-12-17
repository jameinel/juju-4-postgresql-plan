# Raw Juju scale benchmark data

[`data/`](data/) preserves the original `operations.csv` and `phases.csv`
for 52 harness runs, including completed sweeps, pilots, and failed setup
attempts. Paths retain their original run directory names.
[`runs.csv`](data/runs.csv) indexes the directories and records the
allowlisted harness settings. Older runs without explicit workload and
trial settings used one mixed sweep unless a trial count was recorded.
Raw logs, status snapshots, bootstrap config, and URLs are not archived here.

[`data/dummy-load-4x4-20261215.csv`](data/dummy-load-4x4-20261215.csv)
records the first single-controller `dummy-load` pass, in execution order.
The [investigation](../investigations/dummy-load-controller-scaling.md#first-single-controller-44-pass-2026-12-15)
documents the matching and limitations. Hops and pooled p50/p95 are from
each full 60-second run window. Completed RPCs and host swap pages are
counter deltas between the first and last telemetry samples inside that
window; `rpc_sample_s` is the denominator, not the full window. The
incomplete PostgreSQL attempt has telemetry but no clean hop result.
There is one successful trial per point, not a repeated sweep.

[`data/dummy-load-bracket-20261215.csv`](data/dummy-load-bracket-20261215.csv)
records the dqlite 4×4 repeats and the three single-controller 4×8
relation brackets, in execution order within each backend. See the
[comparison table](../investigations/dummy-load-controller-scaling.md#single-controller-48-comparison).
Only `ok` rows have validated hop results. The incomplete PostgreSQL
24-ring window retains RPC and host telemetry; its clean retry is
the second attempt of the same trial.
`agent_cpu_cores` measures the controller agent process, not its VM or
external database nodes. RPC counts and process CPU are deltas over
`rpc_sample_s`; host pressure is the share of the in-window host
sample interval spent fully stalled. Available memory is host-wide,
not per component.

## Dqlite HA dummy-load sweep (2026-12-16)

[`data/dummy-load-dqlite-ha-20261216.csv`](data/dummy-load-dqlite-ha-20261216.csv)
records two sequential passes on the retained 4×8 relation fleet, spread
across four models. The same PoC revision (`e61b01df84`) ran on three
4-vCPU, 8-GiB Juju controller VMs and three dqlite voters on one host.
The PostgreSQL and MongoDB benchmark controller VMs and their workload
fleets were stopped; the external PostgreSQL cluster remained running.
Each successful point used 30 seconds of warm-up and a 60-second window.

| Active rings | Initial: hops/s · hop p95 | Repeat: hops/s · hop p95 |
|---:|---:|---:|
| 1 | 2.33 · 527 ms | — |
| 2 | 4.77 · 484 ms | — |
| 4 | 7.43 · 834 ms | 7.68 · 673 ms |
| 8 | 10.08 · 1,188 ms | 9.23 · 1,284 ms |
| 12 | — | 9.37 · 3,253 ms |
| 16 | 10.15 · 4,669 ms | 9.38 · 5,424 ms |

Throughput flattened at roughly 9–10 hops/s above eight rings, while
p95 increased. The previous single-controller 4×8 dqlite reference
delivered 41.17–41.60 hops/s at 16 rings; host conditions and the idle
controller footprint differed, so this is not an isolated backend
comparison. These are individual sequential trials, not confidence
intervals. Three voter members and the same Raft leader were verified
at trial boundaries; that does not exclude transient elections.

The repeat 20-ring attempt timed out waiting 30 seconds for a `begin`
action before measurement began. Its receipt is incomplete; the
harness attempted to halt all selected units, and every workload unit
was subsequently observed halted or expired. No 24–32-ring points
were attempted. Do not treat the timeout as proof that the action
failed or as a timed throughput result. The flat throughput, rising
latency, and timeout under increasing load are consistent with the HA
deployment saturating; they do not establish the timeout's specific
cause.

The [fleet coordination design](../upstream/4.1-dummy-load-charm/status.md#fleet-coordination-design-2026-12-16)
starts rings at a slow warm-up pace, so late schedules can arrive before
the fleet generates full load. The worker changes are implemented
locally; this result predates them and the coordinator remains proposed.

CSV hop latency is pooled within each window. Total and per-controller
RPC rates and host swap/pressure use the first and last samples inside
that window; `rpc_sample_s` is their approximate elapsed time. The
three controller samples are collected sequentially within each sample,
not at an identical instant. `drain_s` includes halt actions but excludes
post-halt checks and collection. The 10% host full-I/O guard did not
trip. Some windows had swap-outs below the 4,096-page guard, including
the initial four-ring and repeat eight- and 16-ring points. Raw logs and
receipts remain private. An earlier exploratory pass with the other
controller VMs running is not included in this archive.

## PostgreSQL dummy-load pilot with one API server missing (2026-12-16)

Ran a matching 4×8 spread relation fleet and 30-second warm-up /
60-second window with three PostgreSQL-backed Juju controller VMs at the
same PoC revision. PostgreSQL 16.15 had a primary, one synchronous standby, and
one streaming replica on the same host. Before each block, analyzed
1,016 tables across the four workload model schemas. Used model pool
limit 3, matching the prior single-controller PostgreSQL baseline, and
restored the previous limit of 2 after each block.

| Active rings | PostgreSQL HA hops/s | Hop p95 | Host full I/O pressure |
|---:|---:|---:|---:|
| 1 | 2.70 | 382 ms | 0.61% |
| 2 | 5.40 | 381 ms | 0.93% |
| 4 | 10.82 | 390 ms | 2.47% |
| 8 | 22.17 | 388 ms | 2.91% |
| 16 | 47.38 | 381 ms | 4.94% |

Each row is one successful trial; the one-ring trial preceded the
others. The first two-ring attempt completed but crossed the host
swap-out guard (5,038 pages versus 4,096) and is diagnostic only.
After the host settled, its retry and the 4–16-ring points had no
swap-outs in the sampled windows. The four-ring window had 8,209
swap-ins. Full I/O pressure remained below the 10% guard.

At 16 rings the three controller API rates were approximately 286,
287, and 0 completed RPCs/s, respectively. The third controller's agent
and unit reported active, but its API server did not start or listen on
port 17070. Another controller logged connection refusals to that port
before and throughout the trials. The dependency engine reported
`http-server-args` unavailable because `is-bootstrap-flag` was not
set. The benchmark preflight checked unit and machine status, not API
listener readiness, and missed this. These are two-serving-controller
diagnostic results, not a
healthy three-controller HA comparison or a failover test.

After the trials, controller 2 repeatedly reported `missing APIPort not
valid` from its bootstrap worker. At the running revision
`e61b01df84`, bootstrap startup values capture the agent configuration
when the dependency engine starts, and validation rejects a missing API
port before checking whether bootstrap is required. The persisted
configuration later contained port 17070. Controller 1's
`machine-converter` bounced its agent during startup; controller 2's
logs showed no equivalent bounce. This supports a stale startup
configuration explanation, but does not establish why controller 2 did
not bounce. The relevant startup and converter code was unchanged in
the local PoC head `8458846083`.

Restarting only controller 2's agent at 21:39 UTC restored its API
listener. All three ports responded, controller 2 recorded successful
login and authenticated `FullStatus` and `Ping` requests, and the
PostgreSQL primary and two replicas remained healthy. This is a
recovery, not a fix for the startup race. Before another HA benchmark,
strengthen the preflight to require each API server to serve
authenticated requests; active units and agents alone are insufficient.
The earlier measurements remain two-server diagnostics.

Dqlite HA delivered 9.38–10.15 hops/s in two 16-ring trials under the
same fleet shape, but the backend deployments, additional PostgreSQL
database nodes, API availability, and host conditions differ. Raw
receipts and per-controller metrics remain private.

### Three-serving-controller retry, stopped early (2026-12-16)

Retried the same 4×8 spread fleet, PoC build, pool limit 3, 30-second
warm-up and 60-second windows after controller 2 recovered. Before and
after each completed point, all three API listeners and fresh
authenticated ping traffic were verified, as were PostgreSQL replica
roles. All three controllers recorded RPCs during each window.

| Active rings | Hops/s | Hop p95 | Controller RPCs/s (0 / 1 / 2) |
|---:|---:|---:|---:|
| 1 | 2.70 | 387 ms | 34.51 / 3.20 / 0.07 |
| 2 | 5.40 | 387 ms | 66.78 / 2.45 / 0.07 |
| 4 | 10.82 | 390 ms | 132.23 / 2.62 / 0.07 |

Each row is one trial; host pressure stayed below the existing guards.
The two-ring window had 152 swap-out pages. Traffic was highly skewed
toward controller 0; controller 2's rate is consistent with background
pings, not a meaningful share of workload RPCs. These results establish
neither balanced distribution nor full HA acceptance.

At the user's request the eight-ring trial was interrupted and is not a
result; 16 rings were not attempted. The workload units were verified
halted, the original pool limit 2 was restored, and no benchmark process
remained. Raw receipts and per-controller telemetry remain private.

Afterward, restarted only controller 0's agent to redistribute clients.
Before the restart, active `api` connection gauges were 46 / 60 / 2 on
controllers 0 / 1 / 2. At 21:58–21:59 UTC, two samples 20 seconds apart
both showed 16 / 69 / 23 (approximately 15% / 64% / 21%). All three
API ports and controller units were healthy, PostgreSQL replicas were
streaming, and workload units remained halted. Connection counts are
not a measurement of workload RPC distribution under load.

Restarted controller 1's agent next. Two samples at 22:00–22:01 UTC
showed 32 / 32 / 44 active API connections (approximately 30% / 30% /
41%). All controller units and API listeners were healthy, PostgreSQL
replicas were streaming, and workload units remained halted. No
benchmark was run after these restarts.

This connection distribution is close enough for now. If targeted
reconnection is needed later, one possible alternative to restarting an
agent is to preview an exact established API socket by client address
and port, then forcibly close it with `ss -K`. This is untested here,
interrupts in-flight requests, and does not guarantee a different
controller on reconnect.

### Three-serving-controller sweep after redistribution (2026-12-16)

Repeated the 1–16-ring sweep after the agent restarts, using the same
4×8 fleet, PoC revision, 30-second warm-up, 60-second windows and
PostgreSQL model pool limit 3 as the earlier pilot. Continued at 20, 24,
28 and 32 rings in a separate block with the same settings. Analyzed
1,016 tables across the workload schemas before each block and restored
the original pool limit 2 after each. The unrelated dqlite and MongoDB
controller VMs remained stopped; the replicated PostgreSQL cluster
remained running.

| Active rings | Hops/s | Hop p95 | Controller RPCs/s (0 / 1 / 2) |
|---:|---:|---:|---:|
| 1 | 2.95 | 384 ms | 19.02 / 19.11 / 1.98 |
| 2 | 5.82 | 385 ms | 36.25 / 19.56 / 18.67 |
| 4 | 12.68 | 376 ms | 57.84 / 40.04 / 58.62 |
| 8 | 24.48 | 374 ms | 112.13 / 40.60 / 149.07 |
| 16 | 46.87 | 382 ms | 194.01 / 110.62 / 262.30 |
| 20 | 58.73 | 384 ms | 231.11 / 178.02 / 300.69 |
| 24 | 70.45 | 382 ms | 284.29 / 212.58 / 353.76 |
| 28 | 81.43 | 388 ms | 316.58 / 280.58 / 385.48 |
| 32 | 91.17 | 419 ms | 351.74 / 333.18 / 439.87 |

Each row is one successful trial, not a confidence interval. All three
controllers had active listeners and fresh authenticated ping traffic
at trial boundaries, and all served RPCs during every window. The
primary, synchronous standby and streaming replica were healthy at
those boundaries; controller agent hashes matched and no agent restarted
during a measurement. These checks do not establish full HA
lease/failover acceptance.

Before each block, a 30-second host check showed no swap-outs, about
28 GiB available memory and low full-I/O and full-memory pressure.
There were 180 and 393 swap-ins in those checks, respectively. No
1–16-ring window had swap-outs; the 24- and 28-ring windows had 454
and 1 swap-out pages, below the 4,096-page guard. Full-I/O pressure
peaked at 6.58%, below the 10% guard. The
[sanitized CSV](data/dummy-load-postgresql-ha-20261216.csv) includes
swap-ins, pressure and timing details. As with the dqlite archive,
per-controller metrics were sampled sequentially and rates span the
first and last samples inside each measurement window. Raw receipts
remain private. All workload units were halted after the sweep.

Throughput continued to increase through 32 rings; hop p95 increased
from 388 ms at 28 rings to 419 ms at 32. One trial per point does not
establish whether that increase is repeatable or where saturation lies.

At 16 rings this trial delivered 46.87 hops/s versus 9.38–10.15
hops/s in the two dqlite HA trials above. These are exploratory
single trials with differing backend deployments and host conditions,
not an isolated backend comparison.

### MongoDB HA redeployment preparation (2026-12-16)

The retained Juju 3.6 controller restarted with a different DHCP address,
preventing its API and MongoDB replica set from using their recorded
address. Reserved its original address, `10.12.45.181`, on that VM's
LXD NIC and confirmed the API recovered. An `enable-ha` attempt omitted
`virt-type=virtual-machine`, so the two new members were containers,
not the intended matched VMs. At the user's direction, deleted the
old controller's three instances and its 48 recorded workload
containers (the 4×4 and 4×8 fleets), then unregistered the controller.
Juju's graceful controller destruction had stalled on stopped workload
machines; LXD removed the verified instances directly.

The superseded PostgreSQL and dqlite 4×4 models were separately
restarted and destroyed through Juju. For each backend, verified the
four 4×8 models and their 32 stopped containers remain. The dqlite
voters were healthy afterward, and an immediate check found no
matching stale-worker errors or retained workers for the deleted
models. The PostgreSQL and dqlite controllers are now stopped; the
external PostgreSQL cluster remains running.

Bootstrapped a fresh Juju 3.6.31 MongoDB controller and expanded it to
three 4-vCPU, 8-GiB VMs using explicit VM constraints. All three have
votes, their API listeners are active, and MongoDB reports one primary
and two secondaries with consistent membership. Provisioning one new
4×8 workload fleet was interrupted by a Charmhub HTML error during the
second model. The first model was intact, the second partially
deployed, and an empty third model had been created before setup
stopped. Resumed those same models and completed the fourth; all four
models had eight healthy rings and unique containers before testing.

### MongoDB HA sweep (2026-12-17 UTC)

Ran one 30-second warm-up and 60-second window per point on the fresh
Juju 3.6.31 controller and its reusable 4×8 fleet. Other benchmark
controller VMs remained stopped; the external PostgreSQL cluster
remained running.

| Active rings | Hops/s | Hop p95 | Controller RPCs/s (0 / 1 / 2) |
|---:|---:|---:|---:|
| 1 | 3.25 | 351 ms | 2.96 / 60.64 / 2.20 |
| 2 | 6.67 | 327 ms | 2.65 / 93.18 / 32.34 |
| 4 | 13.50 | 323 ms | 64.04 / 123.78 / 61.98 |
| 8 | 23.03 | 452 ms | 134.76 / 184.31 / 105.65 |
| 16 | 47.62 | 409 ms | 242.49 / 428.41 / 187.49 |
| 20 | 58.80 | 385 ms | 375.16 / 478.03 / 212.78 |
| 24 | 66.83 | 497 ms | 431.28 / 531.38 / 252.81 |
| 28 | 77.23 | 436 ms | 530.93 / 580.35 / 303.88 |
| 32 | 87.42 | 408 ms | 593.83 / 617.52 / 370.39 |

These are individual exploratory trials, not repeated comparisons.
Throughput increased through 32 rings. At that point, the workload's
`Uniter.CommitHookChanges` RPC rate was approximately 33 / 34 / 21 per
second across the controllers, showing activity on all three. Total RPC
rates also include background traffic.

At trial boundaries all three controllers had votes, active listeners,
fresh authenticated pings, and matching binaries; MongoDB reported one
primary and two secondaries with consistent membership. The role check
does not measure replication lag or prove failover acceptance. No
controller agent restarted during a measurement.

The initial 30-second host check had no swap-outs, 23.42 GiB available
at its lower endpoint, and 0.80% full-I/O pressure. No window crossed
the host guards; full-I/O pressure peaked at 8.30%, and the 4- and
8-ring windows had 22 and 8 swap-out pages. All 64 workload units were
halted afterward. The [sanitized CSV](data/dummy-load-mongodb-ha-20261217.csv)
contains the host and RPC measurements. Rates use the first and last
in-window samples, taken sequentially across controllers; raw receipts
remain private.

The 16-ring result was 47.62 hops/s, versus 46.87 for the PostgreSQL
trial and 9.38–10.15 for the dqlite HA trials above. Different Juju
versions, database deployments, RPC mixes and host conditions prevent
an isolated backend comparison.

### Standalone PostgreSQL, single Juju controller (2026-12-17 UTC)

Ran a fresh four-model 4×8 fleet against one Juju controller VM and
one standalone PostgreSQL container. Both used the same PoC agent
revision and controller sizing as the replicated-database baseline.
PostgreSQL was 16.15, charm revision 1261, with 2 CPUs and 4 GiB,
`shared_buffers=1GB`, `effective_cache_size=3GB`, 224 connections,
`synchronous_commit=on`, `fsync=on`, and `full_page_writes=on`.
The controller's model pool limit was 3. Analyzed all 1,016 tables
across the four workload schemas before the sweep.

| Active rings | Hops/s | Hop p95 | Controller RPCs/s |
|---:|---:|---:|---:|
| 1 | 2.67 | 392 ms | 36.71 |
| 2 | 5.52 | 387 ms | 70.11 |
| 4 | 10.95 | 383 ms | 136.38 |
| 8 | 22.25 | 386 ms | 272.12 |
| 16 | 45.32 | 386 ms | 546.86 |
| 20 | 56.87 | 386 ms | 685.48 |
| 24 | 64.68 | 395 ms | 782.98 |
| 28 | 80.08 | 386 ms | 969.42 |
| 32 | 89.15 | 391 ms | 1,077.31 |

Each point is one 60-second trial after 30 seconds of warm-up.
Throughput rose through 32 rings; this does not establish a ceiling.
The [sanitized CSV](data/dummy-load-postgresql-single-20261217.csv)
includes pooled p50, timing and host telemetry. RPC and host rates use
the first and last samples inside each measurement window.

The database reported a single running primary at each trial boundary;
the Juju agent hash matched the earlier benchmark and its process did
not restart during the sweep. All 64 workload units were halted after
the last point. The initial 30-second host check had no swap-outs,
0.65% full-I/O pressure, and at least 32.40 GiB available at its
endpoints. No window crossed a host guard or had sampled swap-outs;
full-I/O pressure ranged from 0.54% to 2.59%. Other benchmark Juju
controllers were stopped, but the separate replicated PostgreSQL
cluster remained running.

The earlier one-Juju, three-PostgreSQL-member rerun measured
43.85–45.22 hops/s at 16 rings and 91.52–92.52 at 32 across three
trials each, versus 45.32 and 89.15 here. Different fleets, host
conditions and trial counts prevent attributing the difference to
replication alone.

On December 17, gracefully destroyed the single-node Juju controller,
its four workload models and 32 containers, then the dedicated
standalone PostgreSQL model and its storage. Verified those instances
and models were absent; the replicated PostgreSQL and test-server
models remain. The LXD default pool had approximately 29.95 GiB free.

### Standalone PostgreSQL 18, single Juju controller (2026-12-17 UTC)

Ran a fresh four-model 4×8 fleet with one Juju controller and one
PostgreSQL 18.7 server from `charmed-postgresql` snap revision 465
(`18/edge`). The snap ran under a standalone Patroni configuration,
not the PostgreSQL charm. The same PoC agent hash, 4-CPU/8-GiB
controller, model pool limit of 3, 2-CPU/4-GiB database container,
1-GiB `shared_buffers`, 3-GiB `effective_cache_size`, 224 connections,
and `synchronous_commit`, `fsync`, and `full_page_writes` set to `on`
were verified. Analyzed all 1,016 workload-model tables before the
sweep and again before the 32-ring retry.

| Active rings | PG 16 hops/s | PG 18 hops/s | PG 16 p95 | PG 18 p95 |
|---:|---:|---:|---:|---:|
| 1 | 2.67 | 2.68 | 392 ms | 393 ms |
| 2 | 5.52 | 5.42 | 387 ms | 387 ms |
| 4 | 10.95 | 10.93 | 383 ms | 384 ms |
| 8 | 22.25 | 21.78 | 386 ms | 387 ms |
| 16 | 45.32 | 42.85 | 386 ms | 396 ms |
| 20 | 56.87 | 54.35 | 386 ms | 403 ms |
| 24 | 64.68 | 69.18 | 395 ms | 379 ms |
| 28 | 80.08 | 79.25 | 386 ms | 384 ms |
| 32 | 89.15 | 92.20 | 391 ms | 374 ms |

Each cell is one trial with a 30-second warm-up and a 60-second
measurement. These unreplicated, sequential runs do not establish a
version effect or a throughput ceiling. The PG 16 server was
charm-managed and used `login_hook`; the PG 18 server did not. PG 18
used `io_method=worker`, `io_workers=3`, and
`effective_io_concurrency=16`. Other defaults and host conditions may
also differ. This is not a PostgreSQL HA or failover test.

The first 32-ring window finished, but a halt action could not be
created, leaving its receipt incomplete. Its remaining unit was halted
separately; the table uses the successful retry. All 64 units were
halted afterward. No measured window crossed the host guards or had
sampled swap-outs; full-I/O pressure ranged from 0.54% to 2.36%.
The 24-ring window sampled 4,563 swap-in pages. The
[sanitized CSV](data/dummy-load-postgresql18-single-20261217.csv)
includes p50, controller RPC and host telemetry; raw receipts remain
private.

On December 17, destroyed the four workload models, their 32
containers, and the Juju controller. Stopped and retained the standalone
PG 18 server. The separate failed charm-test container remains stopped,
and the PG 16 cluster and test-server model remain. The LXD default pool
had approximately 28.53 GiB free afterward.

| Comparison | Data | Interpretation |
|---|---|---|
| 16 models, one controller, mixed | [dqlite and PostgreSQL](data/bench-fixed-25819-16-20261209/) | [Stage 9](../stages/09-bootstrap.md#sixteen-model-repeated-sweep-2026-12-09); not a split baseline |
| 16 models, one controller, split | [dqlite and PostgreSQL](data/bench-single-split-25819-20261210-QGopPK/) | [Matched Stage 10 table](../stages/10-ha.md#single-controller-split-baseline-2026-12-10-utc) |
| 16 models, three controllers, split | [dqlite](data/bench-ha-25819-20261209-z0a6wl/bench-dqlite-3-16-KpEkyr/), [PostgreSQL](data/bench-ha-25819-20261209-z0a6wl/bench-pg-3-16-max224-nh7WvD/) | The PostgreSQL database has one primary and no replicas |
| 16 models, three controllers, PostgreSQL capacity attempt | [112-connection attempt](data/bench-ha-25819-20261209-z0a6wl/bench-pg-3-16-7yjyAb/) | Setup failed before timed load |
| 16 models, three controllers, replicated PostgreSQL | [Successful sweep](data/bench-pg-replicated-e61b0-20261210-COEbjU/sweep/juju-scale-ldyvfnk5/), [first attempt](data/bench-pg-replicated-25819-20261210-CdPTIY/) | [Stage 10 comparison](../stages/10-ha.md#replicated-postgresql-four-worker-rerun-2026-12-10); the first attempt failed during setup |
| Four models, four pairs each | [dqlite and PR 424](data/scale-paired-dqlite-20261211-W3ipfY/), [PostgreSQL pool sweep](data/scale-paired-pool-sweep-20261211-VFsVsK/) | [Stage 10 results and caveats](../stages/10-ha.md#four-models-with-four-independent-pairs-each-2026-12-11-utc) |
| Four models, four pairs each | [MongoDB and single-node PostgreSQL](data/scale-paired-mongo-pg-20261212-h5Ep7y/) | [Stage 10 comparison](../stages/10-ha.md#paired-4x4-comparison) |
| Earlier scales and correctness pilots | [`runs.csv`](data/runs.csv) | See [Stage 9](../stages/09-bootstrap.md) and [Stage 10](../stages/10-ha.md) |

The paired 4x4 load runs use four readers and four paced writers per
model, targeting one config/s per writer, 30 reads per reader, five trials
and 60-second pauses. The
`clients` and `rounds_per_model` index fields are blank for these runs
because they describe per-client rather than per-model settings.
PostgreSQL used pool limits 1, 2 and 3. The dqlite archive includes stock
single-controller and HA runs, PoC HA, stock HA with multithread enabled,
and stock HA with go-dqlite PR 424. The multithread run's
`recoveries.csv` records one retried config lock; PoC and PR recovery-enabled
runs recorded none. Incomplete load runs are not archived.

| Paired 4x4 run | Data |
|---|---|
| Stock dqlite, one controller | [`juju-scale-emndcim_`](data/scale-paired-dqlite-20261211-W3ipfY/juju-scale-emndcim_/) |
| Stock dqlite HA | [`juju-scale-q6k91vdo`](data/scale-paired-dqlite-20261211-W3ipfY/juju-scale-q6k91vdo/) |
| PoC dqlite HA | [`juju-scale-10gl8k5q`](data/scale-paired-dqlite-20261211-W3ipfY/juju-scale-10gl8k5q/) |
| Stock dqlite HA, multithread | [`juju-scale-zpdxo9q8`](data/scale-paired-dqlite-20261211-W3ipfY/juju-scale-zpdxo9q8/) |
| Stock dqlite HA, PR 424 | [`juju-scale-bk8a9i64`](data/scale-paired-dqlite-20261211-W3ipfY/juju-scale-bk8a9i64/) |
| PostgreSQL HA, pool limits 1/2/3 | [`pool-1`](data/scale-paired-pool-sweep-20261211-VFsVsK/pool-1/), [`pool-2`](data/scale-paired-pool-sweep-20261211-VFsVsK/pool-2/), [`pool-3`](data/scale-paired-pool-sweep-20261211-VFsVsK/pool-3/) |
| MongoDB, one controller | [`juju-scale-adezmej8`](data/scale-paired-mongo-pg-20261212-h5Ep7y/juju-scale-adezmej8/) |
| MongoDB, three controllers | [`juju-scale-ic9n6syf`](data/scale-paired-mongo-pg-20261212-h5Ep7y/juju-scale-ic9n6syf/) |
| PostgreSQL, one controller and one database node | [`juju-scale-q5731l39`](data/scale-paired-mongo-pg-20261212-h5Ep7y/juju-scale-q5731l39/) |

Use the **phase** wall time, not the sum of operation times, for
throughput. A completed 16-model split phase times 480 calls of one kind
(16 models × 30 rounds); a mixed phase times 960 calls. Exclude setup,
settle, pauses, and teardown from throughput. `operations.csv` supports
latency percentiles and setup breakdowns. `wait-token` checks the final
token and does not measure per-write relation propagation latency.

To print per-phase operation counts and latency summaries for a run:

```bash
python3 scripts/juju-scale.py summary \
  benchmarks/data/bench-single-split-25819-20261210-QGopPK/dqlite/juju-scale-71n85qem
```
