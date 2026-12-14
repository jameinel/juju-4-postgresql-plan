# Investigation plan: dqlite write throughput in Juju controller HA

Status: source trace complete; write-throughput collapse reproduced on
stock containers, 2026-12-14. Next: I1 and E3 on the retained deployment.
Stock Juju 4.1 investigation; not a PoC stage gate or an approved design
change.
Use only the stock `juju/juju` `4.1` branch and its go-dqlite; no PoC
branch or build is involved. The stock paired runs (`3925cd2e70`)
showed the same HA collapse as the PoC.

## Environment

Iterate on LXD containers, not VMs, for fast startup and low overhead.
The earlier VMs gave no storage isolation either: every LXD pool on this
host is a ZFS or btrfs image file on the same disk.

- Build stock `4.1` at one pinned revision (record it). Bootstrap a
  container controller with `cores=4 mem=8G` constraints, so LXD sets
  CPU and memory limits comparable to the VMs. Record the storage pool.
- **Reproduction gate:** before any instrumentation, run the split
  workload on one controller, then again after expanding to three with
  `juju add-unit -m "$CONTROLLER:controller" controller -n 2`. Smoke
  test with 4 models at 1 and 4 clients; the gate is 16 models at 1, 4
  and 16 clients (`run` requires clients <= models). Report per-trial
  phase time, p95 and errors. Proceed only if HA writes still peak and
  then fall with more clients. If containers show an HA penalty but no
  drop above four clients, check the matched VM shape before concluding
  that the collapse did not reproduce.
- Container bridge RTT is lower than between VMs, which could hide
  round-trip costs (hypothesis 1). Make RTT an explicit variable with
  `tc qdisc ... netem delay` on the controller interfaces (for example
  0, 0.5 and 2 ms). If HA write throughput falls with added delay while
  single-controller throughput does not, remote round trips matter.
- Deploy models once and reuse them across iterations. Change settings
  by controller config (`dqlite-busy-timeout`) or by replacing the agent
  binary and restarting agents one at a time, then verify the leader,
  agent hashes and model health. Avoid model teardown between runs; stock
  4.1 HA has known stale-worker issues after teardown
  ([dqlite-ha-rejoin](dqlite-ha-rejoin.md)).
- E1 needs no Juju: run go-dqlite nodes as plain processes in three
  minimal containers, which start in seconds.
- Before final conclusions, confirm the key result once on the VM shape
  used in the Stage 10 runs.

### Container gate record (2026-12-14 UTC)

- Bootstrapped `dqlite-ha-write-gate` from clean stock `4.1` at
  `463510a07e0eaae79badc8e53e0e97192316e0dc`, go-dqlite `v3.0.4`.
  The new Ubuntu 24.04 container `juju-ec01b1-0` uses the image-backed
  `default` ZFS pool and has `limits.cpu=4` and `limits.memory=8192MiB`.
  Controller charm: `juju-controller` `4.1/stable`, revision 482.
  The running machine agent matched the local stock SHA-256
  `717fb38bb7c7d5e5a9ab55924aa9be8fe2cfb92f302b4a961e6ab3c6869d6268`.
- The isolated client directory could not register an already existing
  LXD certificate. Retried using the existing localhost credential and
  `--no-switch`; no existing deployment was modified. Logs and UUID
  receipts are private in the session's `files/dqlite-ha-gate/`.
- Both four-model smoke runs passed (30 operations per model per phase).
  The HA smoke used four of the 16 deployed models, so it is a health
  check, not a matched performance comparison.
- The matched gate reused all 16 model UUIDs (dense layout, one source
  and three colocated sink units per model). Ran three trials per
  topology, rotating the order of 1, 4 and 16 clients, with 60 s between
  trials and 30 operations per model per phase. Every write phase settled.
  The three active/idle HA units reported three voting members. All
  controller agents matched the stock hash and all containers used the
  same pool and limits. Machine 0 was the Raft leader at the start and end
  of both topologies.
- HA per-direction median ICMP RTT was 0.016–0.019 ms (rounded). Neither
  full sweep showed sustained swap I/O: five-second host samples had no
  swap-out and peak swap-in of 60 KiB/s single and 6 KiB/s HA. No config
  changes, diagnostic builds, or induced delays were used.

Each cell is phase wall time (s) / successful ops/s / CLI p95 (ms) /
CLI errors. CLI errors do not measure internal retries.

| Smoke phase | Clients | One controller | Three controllers |
|---|---:|---:|---:|
| Read | 1 | 9.10 / 13.19 / 94.7 / 0 | 11.67 / 10.29 / 153.0 / 0 |
| Write | 1 | 7.66 / 15.67 / 85.7 / 0 | 11.50 / 10.43 / 156.7 / 0 |
| Read | 4 | 2.05 / 58.52 / 80.2 / 0 | 3.17 / 37.80 / 141.8 / 0 |
| Write | 4 | 1.96 / 61.08 / 79.6 / 0 | 5.13 / 23.40 / 290.9 / 0 |

| Trial | Clients | Single read | Single write | HA read | HA write |
|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 33.36 / 14.39 / 87.7 / 0 | 30.43 / 15.77 / 81.2 / 0 | 50.22 / 9.56 / 160.0 / 0 | 48.82 / 9.83 / 160.0 / 0 |
| 1 | 4 | 8.94 / 53.67 / 92.2 / 0 | 10.31 / 46.57 / 124.1 / 0 | 11.68 / 41.10 / 136.6 / 0 | 22.93 / 20.93 / 403.4 / 0 |
| 1 | 16 | 6.87 / 69.90 / 319.5 / 0 | 8.57 / 55.98 / 461.3 / 0 | 5.29 / 90.78 / 265.4 / 0 | 53.88 / 8.91 / 3645.2 / 0 |
| 2 | 1 | 31.11 / 15.43 / 77.4 / 0 | 28.47 / 16.86 / 73.4 / 0 | 46.41 / 10.34 / 152.1 / 0 | 46.29 / 10.37 / 148.5 / 0 |
| 2 | 4 | 8.35 / 57.50 / 84.3 / 0 | 9.94 / 48.31 / 112.5 / 0 | 11.06 / 43.40 / 134.7 / 0 | 22.80 / 21.06 / 362.4 / 0 |
| 2 | 16 | 5.59 / 85.90 / 248.3 / 0 | 8.23 / 58.31 / 433.0 / 0 | 5.60 / 85.69 / 310.3 / 0 | 51.27 / 9.36 / 3392.8 / 0 |
| 3 | 1 | 30.95 / 15.51 / 77.8 / 0 | 27.59 / 17.40 / 68.3 / 0 | 45.22 / 10.61 / 147.2 / 0 | 47.58 / 10.09 / 148.7 / 0 |
| 3 | 4 | 8.66 / 55.40 / 85.5 / 0 | 9.48 / 50.65 / 110.4 / 0 | 11.49 / 41.79 / 136.9 / 0 | 21.83 / 21.98 / 342.9 / 0 |
| 3 | 16 | 5.53 / 86.79 / 243.3 / 0 | 7.81 / 61.43 / 410.6 / 0 | 5.46 / 87.94 / 287.8 / 0 | 53.71 / 8.94 / 4063.5 / 0 |

**Gate passed.** Mean writes/s at 1, 4 and 16 clients were 16.68, 48.51
and 58.58 on one controller versus 10.10, 21.32 and 9.07 on three.
HA write throughput fell 57% from four to 16 clients in aggregate and
fell in all three trials; at 16 clients it was 6.5x lower than on one
controller. HA write p95 at 16 clients was 3.39–4.06 s, versus
0.41–0.46 s single. This reproduces the falling curve, not the exact
VM penalty or CLI failures. The isolated read phases did not show the
same collapse.

Retained all three voters and 16 models for the stock I1 retry-by-database
sweep and E3. The CLI results cannot distinguish queue expiry from a
stale snapshot or establish where the write cost occurs. VM confirmation
is still required before final attribution.

## Question

With three Juju controllers, dqlite write throughput falls about 10x
while MongoDB and PostgreSQL lose roughly 10-25%. Is that cost inherent to
dqlite, or does it come from how Juju drives dqlite? Which parts can Juju
change, and which need upstream dqlite changes?

## What the existing data already shows

From the [16-model split runs](../stages/10-ha.md#single-controller-split-baseline-2026-12-10-utc)
(dqlite config writes/s, 1 vs 3 controllers):

| Clients | 1 controller | 3 controllers | Ratio |
|---:|---:|---:|---:|
| 1 | 12.00 | 8.16 | 1.5x |
| 2 | 20.83 | 11.39 | 1.8x |
| 4 | 36.61 | 13.86 | 2.6x |
| 8 | 49.10 | 9.75 | 5.0x |
| 16 | 52.22 | 5.35 | 9.8x |

- With one client, the HA write cost is about 1.5x, comparable to the
  other backends. The 10x appears only under concurrency, and HA
  throughput *decreases* above four clients. This is a contention-collapse
  signature, not a fixed per-commit replication cost.
- HA write p95 rose to 6.4 s at 16 clients. In the
  [paired 4x4 runs](../stages/10-ha.md#paired-4x4-comparison), every dqlite
  HA variant hit `max duration exceeded ... database is locked` (Juju's
  25-second retry cap) at least once; single-controller dqlite,
  PostgreSQL and MongoDB did not.
- Paired-workload *reads* fell 4.6x in HA (35.2 to 7.6/s), with 16
  paced writers running concurrently. Split-workload read phases, which
  had no concurrent writes, fell only 68.0 to 43.0/s. The two workloads
  also differ in model layout, so this does not establish that writes
  slow the reads. Paced writers issued 1,120 config calls on one
  controller and 2,587 in HA, because slower reads lengthened the window.
- `GO_DQLITE_MULTITHREAD=1` had no measurable effect (7.89 vs 7.61
  reads/s) and is excluded from this investigation. In go-dqlite v3.0.4
  it only sets the in-process SQLite threading mode, not the dqlite
  server or Raft path. go-dqlite PR 424 (statement caching) also made no
  measurable difference.

## How Juju currently drives dqlite

Facts from stock `4.1` (`463510a07e`, go-dqlite `v3.0.4`):

- Every SQL statement runs on the dqlite Raft leader. A controller that
  is not the leader sends each statement over the network
  (go-dqlite `internal/protocol/connector.go`).
- Transactions are interactive: `BeginTx(ctx, nil)` (deferred `BEGIN`),
  then Go domain code issues statements one by one, then `COMMIT`
  (`internal/database/txn/transaction.go`). Each statement is a client
  round trip, and Go work between statements is part of the transaction.
- SQLite allows one writer per database. A write transaction holds that
  lock from its first write until Raft commits it on a quorum.
- dqlite busy timeout defaults to 1 s (`controller/config.go`,
  `dqlite-busy-timeout`). Juju retries the whole transaction on
  retryable errors with jittered exponential backoff from 1 ms to
  100 ms, for up to 250 attempts or 25 s. Juju retries have no ordering
  or fairness; dqlite separately queues competing writes.
- Each controller opens at most three connections per database
  (`internal/worker/dbaccessor/tracker.go`), so up to nine per database
  across an HA cluster, all on the leader.
- Juju sets no snapshot, network-latency or disk-mode options; dqlite
  defaults apply.

## Hypotheses

Ranked by fit with the evidence. Each experiment below targets one or more.

1. **Remote interactive transactions inflate write-lock hold time.** On a
   single controller, a write transaction is local and commits with one
   local fsync. In HA, two thirds of API calls arrive on followers:
   every statement in the transaction adds a network round trip while
   holding the database write lock, then a quorum commit is added. Lock
   hold time, not commit latency alone, bounds per-database write
   throughput. (Juju usage pattern, amplified by dqlite leader-only
   execution.)
2. **Busy handling plus client-side polling collapses under contention.**
   Deferred `BEGIN` lets read-then-write transactions do work before
   failing to acquire the write lock; whole-transaction retries repeat
   it. A writer can time out in dqlite's server-side queue, or get
   `SQLITE_BUSY_SNAPSHOT` when upgrading a stale read transaction.
   Test whether queue expiry and Juju retries account for the falling
   curve; retry counts alone do not distinguish these cases.
3. **Background writes contend on hot databases.** Leases, presence,
   change-stream bookkeeping and other per-controller workers may triple
   in HA and share the controller database or model databases with the
   workload. (Juju.)
4. **The leader is the single serving node.** All three controllers'
   reads and writes terminate on one dqlite node. Its event loop or CPU
   may saturate, also explaining the slower concurrent reads. (dqlite
   architecture.)
5. **Replication and disk cost.** Quorum fsync on three VMs sharing one
   host disk, and Raft snapshots of all databases, add latency or periodic
   stalls. (dqlite plus benchmark environment.) The 1.5x single-client
   ratio suggests this is not the main factor, but it multiplies lock
   hold time in hypothesis 1.

### Source result: busy timeout spans Raft apply

The local stock bundle identifies itself as `1.18.8@09b5`. At
[`09b5feb62e4d`](https://github.com/canonical/dqlite/tree/09b5feb62e4d4b4f606e452fbcc212338f689a4b),
`src/leader.c:464-491` queues a competing non-read-only statement and
starts its busy timer. The active writer stays active across
`EXEC_WAITING_APPLY`; the Raft callback resumes execution and completion
releases the writer slot and dequeues eligible work (`src/leader.c:549-652`).
Timer expiry returns `RAFT_BUSY`, mapped to `SQLITE_BUSY` by
`src/gateway.c:216-223`. A pending commit does not itself produce an
immediate busy response.

The existing `busy_wait_transaction` and `busy_wait_timeout` cases in
`test/unit/test_concurrency.c` cover dequeue after commit and timer
expiry. `serialization_error` separately expects `SQLITE_BUSY_SNAPSHOT`
when a read transaction tries to upgrade after a competing commit.
Record the exact SQLite result code where available: both errors can
say `database is locked`. This is source evidence, not a runtime test.

## Instrumentation

The goal is to measure where write time goes, not only end-to-end CLI
throughput. Collect everything below on all three controllers, with
timestamps aligned (chrony-synced VMs), for the same workload windows.

### I1. Existing signals; no code change

| Signal | Source | Answers |
|---|---|---|
| `juju_db_txn_requests_total`, `juju_db_txn_retries_total`, `juju_db_errors_total{error}`, `juju_db_duration_seconds{result}` per `namespace` | Agent introspection `/metrics` (`juju_metrics` on each controller), scraped every 5 s | Retry rate per database (controller vs each model): the direct contention indicator. Which databases are hot. |
| Slow statements | `query-tracing-enabled` with a low `query-tracing-threshold` | Individual statements that are slow on the leader. |
| Per-transaction spans (run, each statement, commit) | Agent `open-telemetry-*` settings, sample ratio 1.0 for short runs, exported to a local collector | Statements per transaction, per-statement round-trip time, commit time. Measure the tracing overhead by comparing throughput with and without it. |
| Leader identity and changes | `juju_db_repl` then `.describe-cluster` on a controller, before and after each run | Which node serves all SQL; whether elections occur under load. |
| Go CPU profile and execution trace | `juju_cpu_profile`, `juju_flightrecorder_start`/`stop` on the leader and one follower | Go-side time between statements inside transactions, goroutines blocked in the dqlite client, retry sleeps. |
| Thread CPU, run queue | `pidstat -t -p <jujuagentd> 5` on every VM | Whether the leader's dqlite thread or Go runtime saturates (hypothesis 4). |
| Disk | `iostat -xz 5` on the host and each VM | fsync latency and cross-VM disk contention (hypothesis 5). |
| Network | `ping` and a TCP RTT probe between VMs during load | Cost per remote statement round trip. |
| Off-CPU time | `perf`/`offcputime` (bcc) on the leader for 30 s windows | Whether the leader thread blocks on fsync, locks or network. |
| dqlite/raft internals | `LIBDQLITE_TRACE=1`, `LIBRAFT_TRACE=1` (confirm support in the bundled libdqlite first) for short windows only | Raft append/commit timing and snapshots; very verbose. |

### I2. Gaps that need a diagnostic build

Existing metrics count retries but cannot say who holds the write lock,
for how long, or where the time goes. Add these in a throwaway
diagnostic branch in `internal/database/txn` (not for upstream as is):

- Per-transaction histogram labeled by `namespace`, caller (the domain
  state method that called `Txn`/`StdTxn`, via `runtime.Caller` or the
  existing trace name), and `local_is_leader`:
  total time, attempts, statement count, time to the first write
  statement, time from the first write to commit (write-lock hold
  estimate), and commit time.
- Retry cause split: exact SQLite result code (`SQLITE_BUSY` vs
  `SQLITE_BUSY_SNAPSHOT`), failure at `BEGIN`, a statement, or `COMMIT`,
  time spent waiting before the failure, and retry backoff time.
- A structured log line for any transaction holding the write lock above
  a threshold (for example 250 ms), with caller, namespace, statements
  and node. This identifies the lock holder behind 25-second timeouts.
- go-dqlite client request round-trip time to the leader, by request type.

From these, estimate **write-lock occupancy per database**: the sum of
first-write-to-commit time divided by wall time. Client-observed timing
is a proxy that includes the response round trip; validate where dqlite
acquires and releases the lock before reporting it as a utilization
figure. A database near full occupancy is the serialization point,
whatever the per-commit latency.

## Experiments

Use the container environment above unless stated.
Keep the stock revision pinned. Change one variable per comparison.
Record the Raft leader, per-node CPU per thread (`pidstat -t`),
`iostat -xz`, host swap and inter-node RTT for every run.

### E1. dqlite engine floor, without Juju

A standalone go-dqlite harness in three minimal containers (no Juju
agents), with topologies of 1 node, 3 voters with the client on the
leader, and 3 voters with the client on a follower. Start with two
transaction shapes at concurrency 1, 4 and 16 against one database:

- an autocommit single-row upsert;
- one representative Juju-shaped transaction, copied from the stock
  `SetConfigs` write path (its statements, read-then-write order and
  deferred `BEGIN`).

Measure commits/s, latency percentiles and `SQLITE_BUSY` counts. A
collapse here shows that dqlite with that transaction shape can
reproduce it without Juju. A negative result rules out only the tested
shape. Extend the matrix (statement count, think time, busy timeout,
many databases) only for a question this leaves open.

### E2. Attribute Juju's write transactions

First with I1 only (stock binaries), then with the I2 diagnostic build.
On single-controller and HA deployments, repeat the 16-model split write
phase at 1, 4 and 16 clients. Also record 10 minutes of an idle
controller with the 16 models deployed, so background writes per
database are measured separately from the workload.

Result:

- Estimated write-lock occupancy per database, single vs HA, by client
  count.
- Top callers ranked by total write-lock hold time and by retries,
  including those for config writes (`SetConfigs`) versus background
  workers (leases, presence, change stream, status, uniter state).
- Hold-time breakdown for the main callers: statement round trips,
  Go work between statements, commit, and busy waits.
- The background write rate added by two more controllers.

If one database (for example the controller database) is saturated by
background writes, the problem is Juju's write placement. If a model
database is saturated by a few long transactions from followers,
hypothesis 1 dominates.

### E3. Leader locality A/B

Stock binaries, I1 signals only, on the HA gate deployment at 16
clients. Run normal routing, leader-only, follower-only and normal
routing again, then repeat the leader/follower pair in reverse order.
Pin the CLI with a dedicated `JUJU_DATA` listing one API address. The
client may learn other addresses at login, so confirm from per-node API
counters which node served the calls, and record which node held Raft
leadership throughout.

A leader-only improvement supports hypothesis 1, but leader-only
routing also concentrates API load on one node. It does not by itself
separate statement RTT from API-node load; the netem RTT sweep and E1
address that.

Optional, for the read slowdown only: on the same paired 4x4
deployment, compare `--writes-per-second 0` and `1` with the reader
count fixed. This isolates the effect of concurrent writes on reads.

### E4. Busy and retry policy A/B

Juju build variants on HA, measured as full throughput-versus-clients
curves: `dqlite-busy-timeout` of 0, 1, 5 and 25 s; `BEGIN IMMEDIATE`
for write transactions; and a per-database, per-controller write
semaphore that admits one writer at a time. A flatter curve without
collapse supports hypothesis 2. These are diagnostic builds, not
proposed patches.

### E5. Leader capacity and storage

Use E2 telemetry for leader thread CPU. Separately, rerun one HA point
with each node's dqlite directory on independent storage, or on tmpfs only
as a diagnostic bound. Record snapshot frequency and stalls during load
(hypotheses 4-5).

## Output and decision

For each experiment, report which single variable changed and how
throughput, latency and retries moved, and what remains unresolved.
RTT, lock hold time and retries interact, so do not apportion the gap
into additive percentages. Then map the measured bottleneck to
candidate levers:

| Measured bottleneck | Juju-layer levers | dqlite/go-dqlite levers |
|---|---|---|
| Long write-lock hold from remote multi-statement transactions | Compute before `BEGIN`; fewer statements; single-statement upserts; run write transactions on the leader's controller (forward the API call or domain operation) | Execute a whole transaction or statement batch in one request; leader-side stored transaction shapes |
| Retry thrash and starvation | `BEGIN IMMEDIATE` for writes; per-database write admission (one writer per controller); tune the existing server-side busy wait | Investigate queue admission and timeout behavior if measured waits warrant it |
| Hot database from background writes | Reduce or batch lease, presence and status writes; move hot rows out of the shared controller database; avoid per-controller duplicate work | None specific |
| Leader CPU or event loop saturation | Fewer round trips; cache read-mostly data; avoid polling queries | Follower or stale reads; multi-threaded leader execution |
| Raft/fsync cost | Fewer, larger commits (batching) | Group commit across databases; snapshot tuning; disk-mode options |

Prefer Juju-layer levers that also help PostgreSQL, such as shorter
transactions and less background churn. Do not implement or propose
either category upstream until the attribution is complete and the user
approves the direction. Report any finding that affects the PostgreSQL
PoC comparison separately.

## Suggested order

1. Complete: trace busy handling in the bundled dqlite source.
2. Complete: reproduce the collapse on stock `4.1` at `463510a07e`.
3. Next, on the same HA deployment with stock binaries: I1 retry counts by
   database during the gate sweep, then E3. This is the first handoff.
4. E1 with its two transaction shapes, in parallel; it needs no Juju.
5. Build the I2 diagnostic branch only for questions steps 2-4 leave
   open, then repeat E2. E4 and E5 follow only if still needed.
