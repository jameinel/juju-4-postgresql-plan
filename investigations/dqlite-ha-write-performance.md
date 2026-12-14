# Investigation plan: dqlite write throughput in Juju controller HA

Status: source trace and stock container reproduction complete;
stock I1 retry sweep and E3 locality comparison complete, 2026-12-14.
Reproduced the ZFS/ext4 Raft I/O path difference and completed the four
paired 4x4 comparison cells. Next: E1 and a matched write-only curve.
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

Retained all three voters and 16 models for stock I1 and E3. The CLI
results cannot distinguish queue expiry from a stale snapshot or establish
where the write cost occurs. VM confirmation is still required before
final attribution.

### I1 result: controller and workload databases both see retryable errors

Replayed one HA sweep on the same 16 models. Scraped stock agent metrics
from each voter in parallel immediately before and after each load phase,
excluding convergence waits. Process start markers were stable across the
sweep. The idle sample was 30 s, not the ten-minute E2 baseline.

`juju_db_txn_retries_total` increments on the **first** attempt as well
as retries (`internal/worker/dbaccessor/tracker.go:254-270`). It is not
a retry count. Subtracting `txn_requests_total` is not exact either:
no-retry callers increment only requests. Use
`juju_db_errors_total{error="dqlite-retryable-error"}` as the count of
retryable failures, not retries actually executed or exact SQLite codes.

| Phase | Clients | Wall time (s) | Controller failures | All 16 workload DB failures | Workload DB min–max |
|---|---:|---:|---:|---:|---:|
| Idle | 0 | 30 | 0 | 0 | 0–0 |
| Read | 1 | 51.10 | 8 | 0 | 0–0 |
| Write | 1 | 50.52 | 13 | 327 | 14–29 |
| Read | 4 | 12.24 | 184 | 0 | 0–0 |
| Write | 4 | 24.15 | 386 | 622 | 18–61 |
| Read | 16 | 6.21 | 1,668 | 0 | 0–0 |
| Write | 16 | 62.93 | 3,776 | 1,449 | 75–104 |

The additional non-workload model namespace had zero retryable failures.
At 16 clients, writes fell to 7.63/s (4.16 s p95; no CLI errors).
The controller database produced most retryable failures at 16 clients,
including during CLI reads. Model failures, by contrast, appeared only
during write phases and were spread across all 16 models. This
identifies where failures occur, not which transactions hold locks or
whether controller contention drives the throughput collapse.

Across each write phase, all 480 `Application.SetConfigs` API calls
landed on machines 0 and 1 (machine 0 took 48–55%); machine 2 served
none. Normal routing on this host does not support a two-thirds
follower-call assumption.

### E3 result: pinning the API to the leader did not recover throughput

Ran six 16-client write-only arms with the same 16 models, 30 config
writes per model per arm, and convergence between arms. All arms used a
fresh client cache per command so learned addresses could not carry
over. The pinned arms selected machine 0 (leader) or machine 1
(follower). The stock `Application.SetConfigs` API counters verified
all 480 calls in each arm. All nodes reported machine 0 as Raft leader
at every arm boundary, with stable process start markers. All write
phases and settles passed; there were no CLI errors.

| Arm | API route | Wall time (s) | Writes/s | CLI p95 (s) | API calls (0 / 1 / 2) | Controller retryable failures | Model retryable failures |
|---:|---|---:|---:|---:|---|---:|---:|
| 1 | Normal | 63.00 | 7.62 | 4.06 | 243 / 237 / 0 | 2,755 | 1,455 |
| 2 | Leader | 61.76 | 7.77 | 3.57 | 480 / 0 / 0 | 1,309 | 1,365 |
| 3 | Follower | 64.37 | 7.46 | 4.04 | 0 / 480 / 0 | 1,625 | 1,512 |
| 4 | Normal | 58.91 | 8.15 | 4.10 | 244 / 236 / 0 | 2,814 | 1,289 |
| 5 | Follower | 56.78 | 8.45 | 3.52 | 0 / 480 / 0 | 1,523 | 1,261 |
| 6 | Leader | 58.48 | 8.21 | 3.45 | 480 / 0 / 0 | 1,300 | 1,298 |

The leader was faster in the first pair and slower in the reversed pair
(mean 7.99 vs 7.96 writes/s). Both pinned routes still showed the
collapse despite fewer controller retryable failures than normal
routing. This weakens API-to-leader locality as the dominant explanation
on the local bridge; it does not rule out statement RTT at higher
latency or isolate commit cost. The next comparison should vary RTT
explicitly and use E1 to separate dqlite contention from Juju traffic.
Raw metric snapshots and timings are under the private gate artifact
directory; the disposable deployment remains available.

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
   local fsync. In HA, an API call served by a follower sends each
   statement to the Raft leader, adding network round trips while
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
5. **Raft append I/O path and storage cost.** The ZFS-backed controllers
   select a libuv worker-pool path for Raft log writes, while ext4 on
   this host supports submitting Linux AIO with `RWF_NOWAIT` from the
   event loop. Worker dispatch or slower durable writes could lengthen
   Raft apply time and write-lock holds at higher concurrency. ZFS and
   ext4 also differ in allocation, caching, and sync behavior; a
   filesystem A/B alone cannot attribute a difference to worker
   dispatch. Shared-disk quorum I/O and snapshots are separate
   possibilities.

### Source and probe result: ZFS and ext4 select different Raft I/O paths

The bundled libdqlite `1.18.8@09b5` checks the Raft directory at startup.
[`UvFsProbeCapabilities`](https://github.com/canonical/dqlite/blob/09b5feb62e4d4b4f606e452fbcc212338f689a4b/src/raft/uv_fs.c#L1311-L1359)
checks direct I/O and then submits a Linux AIO write with `RWF_NOWAIT`.
[`UvWriterSubmit`](https://github.com/canonical/dqlite/blob/09b5feb62e4d4b4f606e452fbcc212338f689a4b/src/raft/uv_writer.c#L484-L536)
tries event-loop submission when the probe succeeds, otherwise queues
the write on libuv's worker pool. A successful probe still allows
individual submissions or completions returning `EAGAIN` to fall back.
This is the Raft log writer, not a switch for all SQLite I/O.

Called the exact `UvFsProbeCapabilities` function from the stock archive,
using scratch directories rather than live Raft data. On kernel
`7.0.0-48-generic` and OpenZFS `2.4.1-1ubuntu5.1`, all three retained ZFS
controllers returned `async_nowait=0` (five probes each). A separate
Ubuntu 24.04 container on the same ZFS pool compared its ZFS root against
a host ext4 bind mount: all five ZFS probes returned `0`, and all five
ext4 probes returned `1`. Both reported 4,096-byte direct I/O and
fallocate support. The ext4 host probe independently returned `1` five
times. This reproduces the capability difference, not a difference in
commit latency or throughput. The matched probe container was removed;
the existing gate was not changed.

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
| `juju_db_txn_requests_total`, `juju_db_txn_retries_total`, `juju_db_errors_total{error}`, `juju_db_duration_seconds{result}` per `namespace` | Agent introspection `/metrics` on each controller, sampled across each phase | Retryable-failure deltas by database, not exact retry counts or SQLite error codes. |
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

**E5a. ZFS vs. ext4.** Start with the E1 harness. Run the same stock
binary in the same container shape with freshly initialized Raft
directories on ZFS and ext4. Use the same physical device, node and
client placement, limits, and transaction shapes. Run one- and
three-voter sweeps at 1, 4 and 16 clients, reversing filesystem order
across repetitions. Check each node's actual Raft-directory filesystem
and probe result. Keep ext4 outside the ZFS volume; leave the retained
Juju gate untouched. Compare committed writes/s, p95, busy codes, and
Raft append/apply latency if observable. Capture actual NOWAIT and
worker-pool submissions in separate short diagnostic windows so tracing
does not perturb the timed runs.

For the VM confirmation, record both the guest filesystem at the Raft
directory and the host backing store. Guest ext4 may select NOWAIT even
when the virtual disk is backed by ZFS, but ZFS can still affect durable
write latency below the guest. Probe inside the guest; do not infer
either layer from the other. Use the matched container comparison first
to avoid changing virtualization and filesystems in the same A/B.

#### Paired benchmark script validation (2026-12-14 UTC)

The split commands in [`scripts/README.md`](../scripts/README.md) run
the historical paired 4x4 shape, not the 16-model dense split gate.
The comparable earlier stock HA reference is 7.61 +/- 0.22 reads/s
with 16 readers at 30 reads each and 16 writers paced at one config
call/s each, using stock `3925cd2e70` on VMs.

On the retained ZFS controller, `scale-setup.py` recorded four new
model UUIDs, provisioned all 16 machines and submitted deployment and
integration for both charms. The units stayed at `agent initialising`;
sampled unit logs stopped at the charm download from the API server.
Setup hit its convergence deadline, so no ZFS timing comparison was
made. The original 16 dense workload models were not changed.

The [upstream breakout candidate](../UPSTREAM-PLAN.md#charm-downloads-stall-on-an-existing-ha-controller-2026-12-14)
tracks the charm download stall separately.

A separate `dqlite-ha-ext4-gate` controller bootstrapped at `463510a07e`
on the `dqlite-gate-ext4` directory pool. Verified ext4 at the Raft
directory, the stock agent hash, the same controller limits, and
`async_nowait=1`. All four models converged using the new setup script
before adding replicas. The one- and three-controller arms reuse these
paired models; their workload containers remain on the default ZFS pool.

After both arms finished, normally destroyed the 16 retired dense
models by their two original receipts (4 and 12). Verified the exact
UUIDs and all 16 workload instances are absent. Both controllers and
their paired models remain; the ZFS paired setup was not repaired.

#### Matched paired 4x4 comparison: controller ZFS vs. ext4

A fresh `dqlite-ha-zfs-matched` controller on the image-backed
`juju-zfs` pool completed model setup on one voter, then ran the same
paired workload before and after adding two voters. Both deployments
used stock `463510a07e`, matching controller agent hashes, Ubuntu 24.04
LXD controller containers with 4 CPUs and 8 GiB each, and workload
containers on the default ZFS pool. The probe returned
`async_nowait=0` on the ZFS voters and `1` on the ext4 voters.

Each trial ran 16 readers and 16 concurrent writers capped at one config
call/s per writer, with 480 reads and 60 s between trials. Read throughput
is the mean of completed trials; write throughput divides successful
in-window writes by their total read-window time, excluding drain.

| Controller filesystem | Voters | Completed trials | Reads/s +/- sample SD | Writes/s | Read p95 range (s) | Config p95 range (s) |
|---|---:|---:|---:|---:|---:|---:|
| ZFS | 1 | 5 of 5 | 27.79 +/- 1.34 | 16.08 | 0.82–0.92 | 0.73–0.81 |
| ZFS | 3 | 5 of 5 | 9.33 +/- 0.21 | 9.45 | 3.30–3.69 | 3.59–3.92 |
| ext4 | 1 | 5 of 5 | 22.22 +/- 0.51 | 16.14 | 0.99–1.06 | 0.88–0.96 |
| ext4 | 3 | 4 of 5 | 7.42 +/- 0.10 | 7.19 | 4.33–4.70 | 5.66–6.28 |

Ext4 HA trial 5 stopped on a `config-changed` hook error:
`max duration exceeded ... database is locked` while updating relation
settings. The hook subsequently reran successfully; the failed trial is
excluded. No ZFS trials failed. Both filesystems showed about a 3x HA
read slowdown, and ext4 did not avoid the lock failure. ZFS was faster
in absolute HA rates in this comparison. These were sequential runs on
different deployments, not repeated filesystem crossovers, so host
conditions and deployment variation limit attribution of the absolute
gap. The workload is mixed and paced; it does not measure peak
write-only capacity or the dense write-only curve. Raw results are in
the private gate artifacts `paired-zfs-matched/` and `paired-ext4/`.

If ext4 materially changes the falling curve, confirm it with the stock
16-model Juju split workload on a disposable deployment. Before
attributing the result to worker dispatch, compare ext4 with NOWAIT
enabled versus deliberately disabled in a separate diagnostic build;
leave direct I/O and filesystem unchanged. If both filesystems show the
same collapse, the probed path difference is not sufficient to explain
it under those conditions.

**E5b. Capacity and storage bounds.** Use E2 telemetry for leader thread
CPU. If needed, rerun one HA point with independent storage, or with
tmpfs only as a diagnostic bound. Record snapshot frequency and stalls
during load.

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
3. Complete: stock I1 retryable-failure deltas by database and E3
   leader/follower routing on the retained HA deployment.
4. Next: E1 with its two transaction shapes and E5a's matched
   ZFS/ext4 comparison. Run the controlled RTT comparison separately
   on the stock HA deployment without changing storage.
5. Build the I2 diagnostic branch only for questions steps 2-4 leave
   open, then repeat E2. E4 and E5b follow only if still needed.
