# Raw Juju scale benchmark data

[`data/`](data/) preserves the original `operations.csv` and `phases.csv`
for 31 harness runs, including completed sweeps, pilots, and failed setup
attempts. Paths retain their original run directory names.
[`runs.csv`](data/runs.csv) indexes the directories and records the
allowlisted harness settings. Older runs without explicit workload and
trial settings used one mixed sweep unless a trial count was recorded.
Raw logs, status snapshots, bootstrap config, and URLs are not archived here.

| Comparison | Data | Interpretation |
|---|---|---|
| 16 models, one controller, mixed | [dqlite and PostgreSQL](data/bench-fixed-25819-16-20261209/) | [Stage 9](../stages/09-bootstrap.md#sixteen-model-repeated-sweep-2026-12-09); not a split baseline |
| 16 models, one controller, split | [dqlite and PostgreSQL](data/bench-single-split-25819-20261210-QGopPK/) | [Matched Stage 10 table](../stages/10-ha.md#single-controller-split-baseline-2026-12-10-utc) |
| 16 models, three controllers, split | [dqlite](data/bench-ha-25819-20261209-z0a6wl/bench-dqlite-3-16-KpEkyr/), [PostgreSQL](data/bench-ha-25819-20261209-z0a6wl/bench-pg-3-16-max224-nh7WvD/) | The PostgreSQL database has one primary and no replicas |
| 16 models, three controllers, PostgreSQL capacity attempt | [112-connection attempt](data/bench-ha-25819-20261209-z0a6wl/bench-pg-3-16-7yjyAb/) | Setup failed before timed load |
| 16 models, three controllers, replicated PostgreSQL | [First attempt](data/bench-pg-replicated-25819-20261210-CdPTIY/) | Setup failed before timed load; no replication throughput result |
| Earlier scales and correctness pilots | [`runs.csv`](data/runs.csv) | See [Stage 9](../stages/09-bootstrap.md) and [Stage 10](../stages/10-ha.md) |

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
