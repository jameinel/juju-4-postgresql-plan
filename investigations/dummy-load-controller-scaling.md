# Investigation plan: Juju controller scaling with dummy-load

Status: three-backend 4×4 pilot first pass complete 2026-12-15. The
[dummy-load harness](../scripts/README.md#agent-driven-dummy-load-benchmark)
is separate from the historical CLI workload. No repeated sweep yet.
Next: bracket where dqlite throughput stops scaling, then repeat the
points around that change. This is exploratory, not a
[formal D38 acceptance gate](../BENCHMARKS.md#experiment-contract-to-agree-before-execution).

## Questions

- Where does adding active agent streams stop increasing controller throughput
  proportionally? Does the first limit appear in a model, the controller, the
  database, or the workload host?
- At the same active load, what changes when traffic is concentrated in one
  model, distributed across more models, or accompanied by more idle models?
- How does stock 4.1 compare with stock 3.6, and how much of the PoC difference
  comes from selecting PostgreSQL rather than dqlite on the same Juju build?

The [`dummy-load` charm](../upstream/4.1-dummy-load-charm/status.md) runs
bounded relation or secret traffic through already-connected unit agents.
Unlike the [historical CLI workload](../BENCHMARKS.md#historical-harness),
the timed path does not launch a CLI process or do a fresh `Admin.Login` for
each operation. Agent reconnects are still possible; record them. This is
not a replacement for the CLI benchmark or a general API capacity test.

## First sweep

Use four models with four independent two-unit ping-pong rings each, one
ring per LXD container: 16 containers, 32 single-unit applications, and 32
units. Wire each ring `a:out` to `b:in` and `b:out` to `a:in`. Use relation
transport, `delay=0`, `jitter=0`, `payload-bytes=0`, and `status-updates=edges`.
Keep the normal update-status cadence and record it.

| Comparison | Hold fixed | Vary |
|---|---|---|
| Idle and 1, 2, 4, 8, 16 active rings | The same 4×4 deployment | Active rings, spread across models where possible |
| Four active rings | The same 4×4 deployment and total active work | All four in one model versus one per model |
| 4×4 versus 16×1, all rings active | 16 rings and containers, 32 apps and units | How many models share the work |
| Quiet-model growth, if the distribution comparison warrants it | Hot models, active rings, and their placement | Batches of additional quiet, populated models; measure an idle baseline at each size |

Run the first two comparisons before provisioning 16×1. For the distribution
comparison, do not leave the other shape's models running on the measured
controller: their idle cost would confound it. Measure the cost of adding
quiet populated models separately; their agents, watchers, and periodic
hooks are part of that cost.

Each ring is a closed-loop client with one token in flight. The observed
~300 ms/hop on 3.6 would imply ~53 hops/s across 16 rings **if** that latency
held. That is neither a target nor an RPC rate. Slower hops reduce offered
load. Compare unpaced throughput curves first; add a paced point with
similar achieved hop rates if we need to compare latency below saturation.

## Reuse and trial protocol

Keep the benchmark controller and workload models between trials. Separate
setup, workload, and cleanup. Record and verify controller and model UUIDs,
machine placement, exact ring wiring, charm revision/base/architecture,
build and running agent identity, backend, and model/charm config before
reuse. Start only the selected rings and keep the rest quiescent. Do not
overlap trials. Preserve the setup receipts for UUID-scoped cleanup; do not
destroy the controller as part of workload cleanup.

1. **Smoke test:** deploy the pinned `juju-qa-dummy-load` revision on the
   intended base. Check readiness, hops in both directions, natural
   completion, and halt/reset behavior. Verify the Charmhub artifact on
   each tested Juju series; the [charm record](../upstream/4.1-dummy-load-charm/status.md#validation-evidence-2026-12-15)
   does not yet establish Charmhub deployment on 3.6.
2. **Measure:** give each ring a unique trial/run ID and a countdown and
   timeout with headroom for seeding, warm-up, and the measurement window.
   Confirm after collection that every selected ring reached both units
   before the common window began and none completed or expired during it.
   Start with a 30 s warm-up after seeding and a 60 s window. Use longer
   idle windows spanning at least two update-status intervals when
   measuring periodic background activity.
3. **Drain and collect:** halt outside the timed window, verify quiescence,
   then fetch the raw unit `events.tsv` files. No `juju status`, `report`,
   or other benchmark CLI polling in the timed window. Count in-window
   positive-countdown `received` events for the selected run IDs; exclude
   seeding and completion-wave traffic. Use synchronized clocks for the
   shared window and cross-unit timestamps.
4. **Repeat:** rotate scale-point and backend order where practical. Aim
   for five measured repetitions per comparison point after the pilot
   (at least three). Preserve failures and retries separately from clean
   trials. A selected ring that stalls, finishes early, or errors is a
   diagnostic outcome, not silently omitted from the denominator.

## Backend and host controls

Start with one controller per deployment, at the same pinned PoC revision
for dqlite and PostgreSQL. Include pinned stock Juju 3.6 (MongoDB) as the
production-generation baseline for the same idle and 1/2/4/8/16 active-ring
sweep and four-ring placement comparison. Match the production 3.6 patch
version if available; otherwise record the exact version difference.
Verify the pinned Charmhub charm on that build before timing. Include
MongoDB's CPU and memory in the resource accounting, even though it runs
on the controller.

Run pinned stock 4.1 at the diagnostic points first. Stock 3.6 versus
stock 4.1 measures the upgrade; stock 4.1 versus PoC dqlite helps
distinguish shared code changes; PoC dqlite versus PoC PostgreSQL holds
the Juju revision fixed. The single-controller 3.6 arm is a production
software baseline, not a reproduction of the production HA topology.

Match controller sizing and topology, workload placement and LXD storage,
and network conditions as far as possible; record deviations, database
settings, and the resources used by the external PostgreSQL server. Run
one arm at a time. Retain another arm only if its idle services do not
materially change host pressure. PostgreSQL needs exclusive use of the
shared test server during runs ([N19](../DECISIONS.md)).

Start at 4 vCPU and 8 GiB per Juju controller on both backends, with a
separate 2 vCPU and 4 GiB per PostgreSQL node. The three-node PostgreSQL
budget is additional, not an equal-total-resource baseline. Prefer Juju
machine constraints for new database nodes; for retained nodes, verify
effective LXD limits directly, including after replacement. Size the
PostgreSQL memory profile for the cap before applying it. These ratios
are starting points, not production sizing guidance: if PostgreSQL is
constrained first, repeat the diagnostic points with a larger database
budget at fixed Juju sizing. Report both tiers and shared disk pressure.

For the PoC PostgreSQL arm, apply
[schema-scoped `ANALYZE`](../stages/11-future-work.md#11-postgresql-planner-statistics)
to the disposable workload model schemas after provisioning and before
warm-up, including any newly added models. Record scope and timing and
label the arm **pre-analyzed**; this does not measure PostgreSQL defaults
or establish a production fix.

Watch workload-host CPU, memory, active swap, and storage latency as well
as controller and database pressure. Do not attribute a plateau to the
backend if the workload host is saturated. A single ring cannot contend
with itself while waiting for the next token, but colocated independent
rings can. The observed hop latency includes commit, delivery, and hook
scheduling, not just hook-lock wait. If container overhead limits the
sweep, compare packed versus spread placement at one fixed model/ring
count and check hook wait and tail latency before adopting denser layouts.
After locating the first meaningful change in the curve, repeat the
nearby points on matched HA topologies and report per-controller results.
A single-host run is not a capacity estimate for controllers on
independent 32 GB hosts.

## Production calibration and results

The reported production scale is about 350 models, 2,300 applications
(many suspected monitoring subordinates), and 6,400 units. Five-minute
update-status intervals would average about 21 hook starts/s across the
fleet if spread evenly. That says nothing by itself about API calls or
writes per hook. Do not shorten the interval or treat these relation rings
as a simulation of monitoring subordinates just to hit a request target.

Check the Grafana expressions behind the reported ~400 API replies/s
and ~7 minutes of API time per second per controller. If they are rates
of the API duration summary's `_count` and `_sum`, they imply about
1.05 s per completed RPC on average; the sum is neither CPU time nor a
direct count of outstanding requests. Break down both rates by facade
and method. Long-lived watcher calls may dominate the duration while
other methods drive database work. Use the observed mix to choose the
next workload (for example, persistent API clients, secret traffic, or
additional quiet model state), rather than targeting 400 RPC/s with
relation traffic alone.

For each measured point retain the shape, placement, active ring IDs,
measurement bounds, and whole-trial result. Report aggregate and per-ring
hops/s, pooled hop p50/p95 from raw samples (not averages of unit
percentiles), actual hook counts by type, and time to quiescence. Compare
RPC rates and duration by facade/method with the idle baseline to estimate
incremental RPCs per hop. Correlate changes with controller CPU and memory,
database waits/retries and connection pressure, and workload-host limits.
Keep raw logs and manifests private; archive only reviewed outputs under
the [benchmark data policy](../benchmarks/README.md).

### Secret-ring follow-up

Production observations suggest a read-heavy background workload with
substantial secret-content traffic. The stock 3.6 relation ring instead
measured about 42/s each for `ReadRemoteSettings` and `CommitHookChanges`
at 16 rings, with essentially no secret-content traffic. Those counters
count RPCs, not hooks, changed databags, or secret revisions. Stock 3.6
also measured about four `SetState` RPCs per dispatched hook in the ring,
so don't estimate hook volume from `SetState / 2` without calibrating it.

After the dqlite relation-only pass, smoke-test `transport=secret` on
both ends of a disposable ring. Verify refresh, obsolete-revision
pruning, and quiescence. Then compare relation and secret transport at
the same ring counts, starting at one ring and a point below the
relation saturation range. Keep placement, payload, and status updates
fixed. Report measured `GetSecretContentInfo` calls per hop and per
dispatched hook, secret revision writes and pruning hooks, throughput,
and tail latency. The ring intentionally combines secret reads and
revision churn; if production has more reads per revision, use a
separate read-heavy profile rather than assuming this workload
reproduces the production request mix.

## PostgreSQL smoke record (2026-12-15)

- Retained `lxd36-pgtest:bench-pg-ha-db` and added a fresh logical database
  `juju_dummy_load` and separate credentials. Set the production charm
  `profile-limit-memory=4096` before applying live LXD caps of two CPUs and
  4 GiB per node. Verified effective cgroups on all three nodes, `1GB`
  `shared_buffers`, `3GB` `effective_cache_size`, and `224` connections.
  PostgreSQL 16.15 had one primary, a synchronous standby, and another
  streaming replica; both had zero reported byte lag after the smoke.
  No failover or capacity test was performed.
- Retained `bench-pg-dummy-smoke` (UUID
  `a6d73470-76f4-4e4c-8891-bb64a6242075`) on a 4 vCPU / 8 GiB LXD VM,
  PoC `e61b01df84db9e67d97879c01e0ad5949842d1c5`. Use
  `--agent-version 4.1-beta3.1` with the matched client and adjacent
  binaries: the default selected the official beta3 agent. That first
  controller used no PostgreSQL schemas, ran no workload, and was removed
  normally. Verified the replacement's running agent hash and the new
  database's expected controller namespaces.
- Workload model `dummy-load-smoke` (UUID
  `299f9986-7fc0-48e8-8a50-3822580b6f4b`) has two units on
  `juju-0b6f4b-0`, pinned to Charmhub `latest/edge` revision 1
  (amd64, Ubuntu 24.04). Ran `ANALYZE` on the 254 tables in only this
  model's schema. Both directions relayed; the 24-step run completed on
  both units. Raw events gave 23 positive-countdown hop samples
  (p50 370 ms, p95 403 ms). Both units halted in a second run, with no
  forwards logged after their halt, and completed a new 8-step run.
  The units were idle afterward. These are smoke timings, not comparative
  performance data.
- No limits were set for database storage I/O.
- Later on December 15, gracefully removed `bench-pg-ha-poc` and its four
  historical workload models, removed its database integrator, and
  dropped only the retired `juju` database after its old sessions were
  checked and terminated. The `juju_dummy_load` database, three-node
  cluster, and separate `lxd36-pgtest:pgtest` model remain.

## Matched PoC harness validation (2026-12-15)

- Retained `bench-dqlite-dummy` (UUID
  `aee67b45-65f2-4d13-8db5-cd77740e6149`) and `bench-pg-dummy-smoke`,
  each running the verified `e61b01df84` agent on a 4 vCPU / 8 GiB
  controller VM. Each has two workload models with two rings per model.
  PostgreSQL also retains the earlier, idle smoke model. The private
  `dqlite-2x2-v2.json` and `pg-2x2.json` manifests record the workload
  UUIDs and placements. Ran model-only `ANALYZE` on 254 tables per new
  PostgreSQL workload model.
- Both backends passed idle, one-ring, two-ring spread, two-ring
  concentrated, and all-four-ring checks (one 12 s window per point).
  Manifest cleanup was verified against an earlier disposable dqlite
  deployment. Concurrent Juju action creation in one PostgreSQL model
  initially rolled back during halt; the harness now serializes action
  submission within each model and runs different models in parallel.
  The failed attempt is not a clean result. All five points passed on
  each backend with the serialized action submission.
- This checked harness behavior, not relative backend throughput.
  Active swap was observed during provisioning, and both controllers
  and their fleets shared the host. Check swap I/O and idle deployment
  cost before provisioning the full sweep or interpreting measurements.

## First single-controller 4×4 pass (2026-12-15)

[Archived trial CSV](../benchmarks/data/dummy-load-4x4-20261215.csv).
The PoC fleets each provisioned four models with four rings. The previous
small test fleets remained idle. Before the run, analyzed the four new
PostgreSQL model schemas. Used one 60 s window per point (30 s warm-up
for active points). These are descriptive samples, not means across trials.
The short idle window only checks harness operation, not the full periodic
background cost.

| Rings and placement | PoC dqlite hops/s; p95 | PoC PostgreSQL hops/s; p95 | Stock 3.6.31 hops/s; p95 |
|---|---:|---:|---:|
| 1 | 2.60; 444 ms | 2.70; 394 ms | 3.77; 279 ms |
| 2, spread | 5.22; 435 ms | 5.38; 385 ms | 7.52; 280 ms |
| 4, spread | 10.73; 400 ms | 10.78; 385 ms | 14.67; 287 ms |
| 4, concentrated | 8.70; 678 ms | 11.55; 377 ms | 14.82; 283 ms |
| 8, spread | 22.37; 405 ms | 22.13; 387 ms | 29.50; 288 ms |
| 16, spread | 41.70; 504 ms | 45.50; 385 ms | 41.92; 436 ms |

All three backends completed the idle point. At 16 rings, in-window
counter deltas measured about 503 completed RPC/s on dqlite, 550 on
PostgreSQL, and 755 on 3.6.31. Treat the rates as version-specific RPC
mixes, not equivalent work. There were no
swap-outs between the first and last in-window telemetry samples at any
of these points; that does not rule out interference from the other
deployments. The PostgreSQL 16-ring measurement window elapsed, but one
halt failed at action creation; the unit was halted separately and the
receipt remains incomplete. The harness now retries only confirmed
action-creation rollbacks, outside the measurement window. The separate
PostgreSQL retry passed, including one such retry during drain. The
subsequent samples were not interleaved with the original PoC points.

The first stock 3.6.31 fleet stalled on two containers without IPv4
addresses in its final model. The user removed that controller. The
replacement (UUID `4ea484f3-c757-4270-8ad6-c0b59a257d43`) had one
container in the same state. Its `systemd-networkd` log showed
`Failed to connect to bus: Too many open files`. Reset and started
networkd in that container only; it acquired IPv4 and registered.
Verified all 16 rings before running the baseline. This did not require
changing host-wide limits. All three running fleets were retained.

## Next run: locate the dqlite saturation point

Use the pinned PoC dqlite controller, not a three-backend matrix. First
repeat the four-ring placement contrast and the 8/16 spread points.
If the workload host has headroom, fix a larger four-model fleet at eight
rings per model and run 8/12/16/20/24/28/32 active rings, spread across
models. Recheck the overlapping 8/16 points on the larger fleet so extra
idle agents are not mistaken for an active-load effect. Quiesce inactive
benchmark fleets if needed before provisioning, and leave the same
instances running for each measured point.

Look for a reproducible drop in hops/s **per ring** accompanied by rising
p95, controller CPU or database waits/retries. Bracket the change and
repeat the points on either side instead of increasing until all rings
fail. Treat host swap, disk pressure, or provisioning failures as a
separate limit, not a dqlite saturation point. Keep HA as a separate
topology experiment.

### Dqlite bracket results (2026-12-15)

Every 20-ring trial had higher p95 than every 16-ring trial. At 24
rings, the two runs with 9.53–10.14% host full I/O pressure managed
20.4–27.9 hops/s; the run at 4.37% reached 45.8 hops/s. No timed
window had swap-outs. The first 24-ring run crossed the 10% host guard
after draining, so 28 and 32 were not tested. This brackets the onset
of tail-latency degradation on this deployment, not a dqlite-only
throughput limit. Repeat the same points with storage contention
controlled before increasing the load.

### PostgreSQL and MongoDB comparison setup (2026-12-15)

Reuse the PoC PostgreSQL and stock 3.6.31 controllers, with a fixed 4×8
relation fleet per backend and only one benchmark fleet running at a
time. Use the same 60-second windows, spread placement, 12/16/20/24
bracket, and host guard as the dqlite runs. Pre-analyze only the four
new PostgreSQL workload schemas.

While provisioning PostgreSQL, the LXD `default` ZFS pool reached
57.66 of 57.71 GiB usable. All three benchmark controller VMs became
unreachable, and PostgreSQL logged `No space left on device`.
Provisioning stopped before any timed trial. With approval, expanded
the loop-backed pool from 60 to 100 GiB (96.46 GiB usable) and
restarted only the three failed benchmark VMs. The PostgreSQL
controller needed additional database recovery: after restarting
Patroni on the two benchmark standby nodes one at a time, a standby
became primary and both replicas were streaming at zero reported lag.
The started PostgreSQL workload models were retained for resumption.
The earlier dqlite bracket predates the storage expansion and controller
restarts.

### PostgreSQL bracket results (2026-12-15)

The four new workload schemas were analyzed before warm-up (1,016
tables total). All accepted windows used the live model pool limit of
three. Two accepted 24-ring runs sustained 67.02–69.00 hops/s at 383–401 ms
p95. The other reached 42.67 hops/s at 803 ms p95 with 9.93% host
full I/O pressure. No timed window had swap-outs. As with dqlite,
the slow 24-ring point coincided with higher host I/O pressure, but
the clean repeats do not establish a PostgreSQL throughput ceiling.
The agents used roughly 0.52–0.54 CPU cores at 16 rings compared to
1.09–1.10 for embedded dqlite; that excludes the PostgreSQL servers
and is not a whole-stack CPU comparison.

A separate 24-ring attempt ran the full window but failed to insert
one halt action afterward. The unit was halted and verified separately.
Retain the failed attempt as telemetry only: 824.7 completed RPCs/s
(68.2 `CommitHookChanges`/s), 7.31% host full I/O pressure, and no
swap-outs. Do not mix it into the hop or latency results. A fresh
24-ring trial replaced it in the bracket.

### Stock 3.6.31 MongoDB bracket results (2026-12-15)

The retained single-controller baseline completed all 14 windows on
its own 4×8 fleet after stopping the PostgreSQL workload containers.
The strongest 24-ring window reached 86.77 hops/s and 1,569 completed
API RPCs/s on one controller. The slowest 24-ring window coincided
with the highest observed host I/O pressure; neither the host guard
nor any timed swap-outs occurred. This is a versioned production
baseline, not a database-only comparison. The relation ring writes
on nearly every hop and does not model production's background
secret reads, leadership traffic, or reconnect bursts.

After both sweeps completed, changed only the retained PostgreSQL
benchmark controller's `model-db-max-connections` from three to two
and verified the live value. No reported PostgreSQL window used the
new setting. Secret mode was not part of this comparison.

### Single-controller 4×8 comparison

Each cell is completed **hops/s · p95 hop latency**. Ranges give the
minimum and maximum across three separate 60-second trials, not pooled
latencies or confidence intervals. Idle and 8 rings had one trial per
backend. The [trial archive](../benchmarks/data/dummy-load-bracket-20261215.csv)
includes the 4×4 dqlite repeats, plus per-window p50, completed API RPCs,
agent CPU, and host memory, swap, and I/O pressure for both fleet sizes.

| Active rings | PoC dqlite | PoC PostgreSQL | Stock 3.6.31 MongoDB |
| ---: | ---: | ---: | ---: |
| 8 | 18.60 · 570 ms | 21.60 · 391 ms | 29.38 · 293 ms |
| 12 | 31.12–32.67 · 461–549 ms | 33.57–34.17 · 377–388 ms | 40.17–43.93 · 297–343 ms |
| 16 | 36.53–40.70 · 537–640 ms | 44.55–45.18 · 385–393 ms | 54.08–59.15 · 290–340 ms |
| 20 | 30.65–41.98 · 682–1,116 ms | 52.37–57.62 · 386–509 ms | 65.40–72.93 · 294–386 ms |
| 24 | 20.42–45.77 · 762–1,992 ms | 42.67–69.00 · 383–803 ms | 64.45–86.77 · 296–446 ms |

At 20 rings, all PostgreSQL trials had higher throughput and lower p95
than all dqlite trials. MongoDB reached the highest observed throughput
at each tested count, but uses an older Juju release. All three showed
slower 24-ring trials at higher host I/O pressure. Dqlite ran before the
ZFS expansion and controller recoveries, so this is not a
storage-controlled comparison.
None of these runs established a backend-only throughput ceiling or
tested more than 24 active rings.

### Single-controller dqlite libuv comparison (2026-12-16)

Reused the same four models and all 32 relation rings on the pinned
PoC controller. Kept the other controllers and PostgreSQL database
nodes running, but paused the MongoDB workload fleet and idle
PostgreSQL smoke workload. The first default-setting pass hit the
10% host full I/O guard at eight rings after a controller restart.
Preserve it as a separate observation, not as the default performance
baseline. The underlying source of that spike was not isolated.

Applied `UV_THREADPOOL_SIZE=8` through a systemd drop-in and verified
it in the running Juju daemon. Removed the drop-in after the tuned
pass, restarted the service, and verified the variable was unset and
the agent hash unchanged before repeating the default arm. Each arm
completed 16 windows; idle, 8, 28, and 32 rings had one window each.
All windows below were 60 seconds, and all loaded points used spread
placement. Cells are completed hops/s · p95 hop latency.

| Active rings | Default repeat | `UV_THREADPOOL_SIZE=8` |
| ---: | ---: | ---: |
| 8 | 21.72 · 422 ms | 21.65 · 452 ms |
| 12 | 32.60–33.02 · 451–463 ms | 29.87–32.52 · 469–588 ms |
| 16 | 41.17–41.60 · 512–526 ms | 37.40–38.35 · 571–607 ms |
| 20 | 45.60–47.82 · 581–637 ms | 42.62–46.37 · 602–667 ms |
| 24 | 44.50–51.02 · 670–765 ms | 43.00–49.28 · 692–800 ms |
| 28 | 44.37 · 941 ms | 43.70 · 894 ms |
| 32 | 48.93 · 889 ms | 44.60 · 995 ms |

Neither complete arm hit the host guard. At 32 rings host full I/O
pressure was 3.76% at default and 3.70% at eight threads. Both arms
roughly plateaued above 20 rings, with higher hop p95 than at 20.
Increasing the pool did not improve this workload. The arms ran in
sequence, not interleaved, and there was just one 28- and 32-ring
trial per arm; this is not evidence that eight is universally worse
or that it behaves the same with three dqlite controller nodes.

### Single-controller PostgreSQL and MongoDB rerun (2026-12-16)

Reused the retained four-model fleets and ran one workload fleet at a
time. Both backends completed three spread trials at each of 16, 24,
and 32 rings, with 30 seconds of warm-up and 60 seconds measured.
PostgreSQL kept its three-member database topology, used a model pool
limit of 3, and analyzed all 1,016 workload-schema tables before each
block. Each backend still used only one Juju API node.

| Active rings | PostgreSQL: hops/s · p95 | MongoDB: hops/s · p95 |
| ---: | ---: | ---: |
| 16 | 43.85–45.22 · 385–421 ms | 59.20–59.45 · 290–294 ms |
| 24 | 68.98–69.70 · 371–387 ms | 84.55–86.80 · 299–341 ms |
| 32 | 91.52–92.52 · 384–408 ms | 109.82–112.23 · 310–337 ms |

Cells show min–max across three trials, not confidence intervals.
At 32 rings PostgreSQL completed 1,103–1,114 RPCs/s, and MongoDB
completed 1,984–2,027 RPCs/s. Both delivered more hops at 32 than at
24 without establishing a throughput ceiling. Host full I/O pressure
was 5.07–7.97% in the accepted PostgreSQL windows and 3.28–3.81% in the
MongoDB windows. This compares the deployed stacks, not isolated
database engines or matched replication topologies.

Four default-dqlite 24-ring controls measured, in order, 51.07, 44.77,
51.12, and 39.62 hops/s at 3.44%, 4.09%, 3.51%, and 5.10% host full
I/O pressure. The final control had a p95 of 1,064 ms, versus
663–763 ms for the previous three. Host conditions were not constant.

Keep the first PostgreSQL 16-ring window (32.37 hops/s, 596 ms p95,
11.56% host full I/O pressure) separate because it crossed the 10%
guard. An install overlapped that attempt; its contribution was not
isolated. A PostgreSQL 24-ring attempt failed to create a `begin`
action before warm-up and had no timed window. Both retries succeeded.
After the sweep, the PostgreSQL pool limit was restored to 2, the
PostgreSQL and MongoDB workload fleets were paused, and the dqlite
workload fleet was resumed.

### Topology follow-ups (proposed)

The single-controller comparison is not a matched replication
comparison: PostgreSQL had a primary, a synchronous standby, and a
second streaming replica. dqlite and MongoDB were single-node.

1. **Standalone PostgreSQL, one Juju controller.** Compare against
   the existing replicated PostgreSQL arm with one Juju controller.
   Keep the PostgreSQL version, primary resource limits, local commit
   durability, Juju build and connection limit, workload layout, and
   pre-run `ANALYZE` matched. Use a separate standalone deployment so
   the retained replicated baseline stays intact. Merely switching to
   asynchronous replication would still leave replica work in the test.
2. **Production-style three-node topologies.** Compare three Juju API
   nodes plus three dqlite members, three MongoDB members, or the
   existing three-member external PostgreSQL cluster. Keep total active
   rings fixed and verify database roles, replication health, and API
   traffic per node. The same-host runs measure the topology's steady
   state, not independent failure domains or production network latency.
   Measure failover and reconnect separately.
3. **PostgreSQL 18 versus 16.** Use a separate PostgreSQL 18 deployment
   and a fresh Juju benchmark database; keep the retained 16 deployment
   intact. Start with one Juju controller and matched database topology,
   resource limits, durability, and effective settings across versions.
   Use the same Juju build, workload, pool limit, and pre-run `ANALYZE`.
   Check bootstrap and a short workload smoke before taking timings.
   Do not compare standalone 18 with replicated 16 as a version test.

   **2026-12-17 experiment:** The PostgreSQL VM charm has no `18` track.
   A local repack of charm revision 1261, changing only its workload
   version and snap revision to PostgreSQL 18.7 (amd64 snap revision 465
   from `18/edge`), installed the expected snap in a separate model.
   Patroni repeatedly failed to bootstrap: the charm configures
   `session_preload_libraries=login_hook`, but the 18.7 snap lacks that
   library and extension. The charm also creates the extension and uses
   it for session role selection. The PostgreSQL 16 snap includes it.
   The experimental container is stopped; no Juju benchmark controller,
   workload fleet, or timing used that deployment. The retained
   PostgreSQL 16 cluster was not modified.

   The follow-up used one PostgreSQL member and one Juju controller:
   PostgreSQL 18 ran from the snap with a separate standalone Patroni
   configuration, without the incompatible charm or login hook. The
   PostgreSQL 16 comparison has different charm and login-time role
   behavior. PostgreSQL 18 HA remains untested; this is not evidence
   that the repacked charm supports it.
   The [standalone sweep](../benchmarks/README.md#standalone-postgresql-18-single-juju-controller-2026-12-17-utc)
   completed through 32 rings, with a retry after an incomplete halt.
   One workload container's cloud-init package update stalled after an
   apt-cache storage error; its update and upgrade were completed
   directly before timing. The workload fleet and Juju controller were
   destroyed after the sweep. The standalone server is stopped and
   retained; the failed charm container also remains stopped.

For the three-controller HA comparison, keep the 30-second warm-up and
60-second measured window, but run a first pass at 8, 16, 24, and 32
rings rather than triplicating every point. Repeat 24 rings as a shared
anchor if it stays under the host guard, then selectively replicate
the knee or a point that would change the conclusion. Stop escalation
if a point crosses the guard. Rotate whole workload fleets between
blocks, not individual trials. The MongoDB rerun took about 20
minutes for nine windows after fleet startup. The 16-ring trials took
120 seconds each, compared with 133–134 seconds at 32 rings: checks,
action submission, drain, and collection add time, but the fixed
90 seconds of warm-up and measurement dominate. This does not change
the methodology for the current single-controller sweep.
