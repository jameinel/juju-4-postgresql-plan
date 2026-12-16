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
failed or as a timed throughput result.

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
