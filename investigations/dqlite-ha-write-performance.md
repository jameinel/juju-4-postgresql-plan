# Investigation plan: dqlite write throughput in Juju controller HA

Status: source trace and stock container reproduction complete;
stock I1 retry sweep and E3 locality comparison complete, 2026-12-14.
Reproduced the ZFS/ext4 Raft I/O path difference and completed the four
paired 4x4 comparison cells and the stock E2 HA profiling pilot.
Next: E1 and a matched write-only curve.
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
| Slow statements | `query-tracing-enabled` with a low `query-tracing-threshold` | Driver round trips to the dqlite leader, logged by the requesting controller; not time spent in SQLite alone. |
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

#### Stock HA profiling pilot (2026-12-14 UTC)

Used the retained `dqlite-ha-zfs-matched` deployment at `463510a07e`,
with machine 0 still Raft leader at every sampled boundary. This is the
paired 4x4 mixed workload (16 readers, 16 writers capped at one call/s
each), not the planned 16-model write-only sweep. All three trials
completed 480 reads and passed final token convergence. In the middle
trial, captured a 30 s Go CPU profile and execution trace on each voter
starting at workload launch. All trials collected per-thread CPU,
host I/O and swap, and before/after metrics.

| Arm | Reads/s | In-window writes/s | CLI config p95 (s) | Controller DB retryable failures | Four workload DBs' retryable failures |
|---|---:|---:|---:|---:|---:|
| Before profiling | 9.30 | 8.97 | 4.10 | 8,893 | 9,109 |
| Go profiles and trace | 8.93 | 9.32 | 3.87 | 8,702 | 10,051 |
| After profiling | 8.70 | 9.57 | 3.80 | 9,752 | 9,848 |

The profiled trial fell between the controls on all three performance
measures. This does not isolate a small instrumentation effect. The
metric windows were 63–65 s and included preflight, write drain and
settling. Every measured successful `SetConfigs` call matched the
per-node API counter total. Both database classes registered substantial
retryable failures; the counters do not identify the SQLite result code.

- A separate 600.4 s idle window with the same four models recorded
  4,592 controller DB transaction requests (7.65/s) and 9,727 workload
  DB requests (16.20/s across all four), with 1 and 17 retryable
  failures, respectively, and zero `SetConfigs` calls. Those are all
  transaction requests, not write counts. Under load the same request
  rates were 237–241/s and 639–659/s, with 135–150 and 144–156
  retryable failures/s, respectively. This shows contention rose with
  load, not what held a lock or how much idle work a single voter does.
- The Go traces show `SetConfigs` goroutines parked in the dqlite
  protocol and also blocked in synchronization paths, including SQL
  connection acquisition. Across the three nodes, `SetConfigs` stacks
  accumulated 79.8 goroutine-seconds of waiting for dqlite replies:
  64.5 under transaction `ExecContext` and 13.5 under `Commit`. They
  also accumulated 42.3 goroutine-seconds of synchronization wait,
  split between 24.1 at the retry timer and 18.2 in `database/sql`
  connection acquisition (rounded). These are aggregate waits across
  concurrent calls in the 30 s capture, not physical network latency
  or a per-request time budget.
- The busiest thread on the leader averaged 17–18% of one CPU during
  load. The busiest thread on each follower averaged 67–68% and
  83%, respectively, versus 1–2% idle. Go pprof did not resolve the
  hot native addresses in the stripped stock binary. Host NVMe write
  `await` had a 0.64–0.66 ms median across interval averages and peak device
  utilization was 61–67%. Those are shared-device measurements, not
  Raft append, apply or fsync timing. Host `perf` was unavailable under
  existing permissions; no host settings were changed.

Two more paired trials enabled stock OpenTelemetry through the
controller's `workload-tracing-config` control socket (sample ratio 1,
tail threshold 0). A local receiver accepted only the three voters and
saved span IDs, timing, status and SQL verbs, not SQL text or values.
All writes converged and the API counters matched the number of captured
`SetConfigs` root spans. The original controller tracing settings were
restored and verified, the receiver stopped, and all voters remained
healthy.

| Arm | Reads/s | In-window writes/s | CLI config p95 (s) | API `SetConfigs` p95 (s) | Failed / observed transaction attempts under `SetConfigs` |
|---|---:|---:|---:|---:|---:|
| OpenTelemetry 1 | 8.31 | 9.76 | 3.91 | 1.37 | 3,218 / 6,078 |
| OpenTelemetry 2 | 9.11 | 9.13 | 4.00 | 2.10 | 3,101 / 5,551 |

Across 1,062 successful API requests, over half of the 11,629 observed
transaction attempts ended with errors (5.6–6.3 failed attempts per
call on average by trial). Each call can make several distinct
transactions; the counts do not identify the SQLite error code.
Observed transaction-attempt spans covered 75–80% of aggregate API
handler time. `Commit` spans covered 10–13%. For the successful
attempts with a visible write statement and commit, commit p50 was
48–49 ms and p95 was 59 ms in both trials. The p95s for CLI and server
are measured over different intervals and cannot be subtracted to
attribute client overhead. Tracing changed throughput in different
directions across the two trials; this is not a controlled overhead
estimate.

Do not use the stock statement spans for a complete breakdown.
720 traced commits lacked the corresponding `BEGIN` span. At
`internal/database/txn/transaction.go:490-534`, the stock adapter
returns a `dqliteSpan` wrapper to the pool before the driver calls
`End`; another statement can reuse it while the first is still active.
That is a plausible source of missing or prematurely ended statement
spans. The independently collected Go runtime trace does not use this
adapter and points first to non-commit dqlite execution waits, then
retry delays and connection acquisition. It cannot say whether the
server was queued on another writer, applying Raft entries, or doing
something else. Fix statement-span ownership in the I2 diagnostic
build, time pool acquisition and retry backoff explicitly, and record
exact busy codes and server-side queue/apply intervals before estimating
lock occupancy or assigning the HA penalty to storage.

Raw profiles and measurements are in the private gate artifact
`e2-stock/run/`. The one-voter and 16-model write-only E2 arms have
not been run with this instrumentation.

#### Optimized build with native symbols

The stock agent was linked with `-s -w`, including under `go-install`.
From the stock source checkout at `463510a07e`, build only the agent
into an existing private absolute `GOBIN` directory:

```bash
make jujuagentd GOBIN="$SYMBOLS_DIR" \
  'CGO_LINK_FLAGS="-linkmode external -extldflags -static $(link_flags_version)"'
```

This keeps the stock tags, optimization and static musl linking; unlike
`DEBUG_JUJU`, it does not add the debug tag or disable Go optimization.
The rebuilt artifact has native dqlite/SQLite/libuv symbols and DWARF,
but a different build ID and nonidentical executable bytes. Use its
matching symbols for new profiles; do not treat it as a drop-in symbol
file for the old binary.

A limited offline check mapped sampled PCs to rebuilt native functions
only where the entire function's code matched at the same address in
the original binary. Several hot functions on both followers were
SQLite parser/tokenizer routines (`yy_find_shift_action`, `yy_reduce`,
and `sqlite3GetToken`). That identifies real native CPU work, but not
its calling path or whether it ran on the busiest thread.

Upgraded only `dqlite-ha-zfs-matched` from local build `4.1.0.1` to
`4.1.0.2` via `juju upgrade-controller --build-agent`, propagating
the same Make linker override. The build number changed, not the
source revision. All three running executables matched the unstripped
artifact's SHA-256 before and after the benchmark. The three voters
were healthy and machine 0 was the Raft leader at both boundaries.

The same paired 4x4 workload completed at 9.39 reads/s and 8.78
in-window writes/s, with 4.23 s CLI config p95 and successful token
convergence. This is close to the earlier profiled run (8.93 reads/s,
9.32 writes/s, 3.87 s CLI config p95), not an estimate of the build
change's effect. The busiest threads used 17%, 67% and 83% of a CPU,
respectively, again putting the heavier CPU work on both followers.

Captured 30 s CPU profiles and Go execution traces on all three voters.
Go pprof still grouped native leaf PCs under `[jujuagentd]` even with
the matching ELF. Resolving those PCs offline with `addr2line` against
the profile's exact build ID recovered names for all 2,690 previously
unnamed locations, without changing sample counts or weights. On
followers 1 and 2, six SQLite parser/tokenizer functions accounted for
4.15 of 26.30 and 5.61 of 30.00 sampled CPU seconds, respectively.
Memory copying and allocation were also prominent. The samples lack
native caller stacks, so these are leaf costs, not time attributed to
Raft. The pinned `src/fsm.c` opens and closes a SQLite connection for
each follower frame application, and `src/vfs.c` runs SQLite setup on
connection open. This is a candidate source of the parser work, not a
confirmed attribution or evidence that it delays quorum. The raw and
symbolized pprof files are in the private `e2-symbolized/profiled/`
artifacts.

#### Synchronous last-login write A/B/A

Stock `Admin.Login` calls `UpdateLastModelLogin` synchronously from
`apiserver/stateauthenticator/auth.go`, after authenticating the user.
The controller DB transaction resolves the active user UUID, then
upserts `model_last_login` for that `(model_uuid, user_uuid)`. This
makes a fresh CLI `juju status` connection a write to the controller DB
even though `FullStatus` itself is read-only. Competing connections for
the same user and model can write the same record; the transaction can
also compete with writers of other records in the controller DB.

On the retained three-voter ZFS controller, compared the symbol-rich
stock build (`4.1.0.2`), a temporary build that skipped only this
timestamp update (`4.1.0.3`), and the identical stock executable
restored under a new build number (`4.1.0.4`). All were based on
`463510a07e`. Authentication, authorization and security logging were
not changed. Each arm ran two read-only trials and two paired mixed
trials on the same four models. Every trial ran 16 readers for 480
status calls. The mixed trials added 16 writers capped at one call/s
each. No pprof or OpenTelemetry was active.

| Workload | Last-login write | CLI reads/s | CLI status p95 (s) | Mean `Admin.Login` (ms) | Mean `FullStatus` RPC (ms) | In-window writes/s | Controller DB retryable failures / transaction requests |
|---|---|---:|---:|---:|---:|---:|---:|
| Read-only | Stock before | 59.37–63.83 | 0.46–0.50 | 113.2 | 35.1 | — | 5,211 / 19,858 |
| Read-only | Skipped | 92.50–92.92 | 0.23–0.24 | 14.5 | 53.0 | — | 1 / 18,755 |
| Read-only | Stock restored | 66.15–69.49 | 0.42–0.43 | 97.5 | 30.9 | — | 4,704 / 19,839 |
| Mixed | Stock before | 8.92–9.15 | 3.57–4.05 | 963.6 | 451.4 | 9.17 | 19,684 / 30,598 |
| Mixed | Skipped | 49.04–55.13 | 0.46–0.64 | 24.4 | 98.0 | 13.65 | 1 / 21,245 |
| Mixed | Stock restored | 9.65–11.06 | 2.90–3.37 | 845.8 | 388.2 | 9.18 | 18,233 / 29,344 |

CLI columns show ranges across two trials; write throughput is the
mean of the two in-window rates and excludes drain. RPC means come
from successful request counter/sum deltas pooled across all voters
and trials, not only the CLI requests inside the timed interval. The
metric windows include preflight and settling plus ongoing agent work;
the login metric does not distinguish users from agents. Retryable
failures are individual observed errors, not a percent of transactions
that failed. Each arm kept one Raft leader at all trial boundaries, but
the rolling upgrades moved leadership from machine 0 to 2 to 1, so
the exact speedup is not a same-leader comparison.

The timestamp write was a major contributor to contention in this
workload. In the read-only run, the CLI sped up even though the
`FullStatus` RPC itself slowed down: the improvement came from the
login path, rather than faster status handling. In the mixed run,
removing the timestamp write also made `FullStatus` faster and almost
eliminated the measured controller DB retryable failures. All four
workload models' last-login timestamps stayed unchanged in the
diagnostic arm and advanced in both stock arms. All trials converged,
the original binary was verified on all three voters after
restoration, and `go test -race ./apiserver/stateauthenticator`
passed on the temporary build. Logs and the one-file patch are in the
private `last-login-ab/` artifacts. This does not test the original
16-model write-only collapse or propose dropping the metadata.

#### Fixed-duration paired trials (2026-12-14 UTC)

The A/B/A above stopped each trial after 480 status calls (30 per
reader), so faster reads shortened the write workload. At 55 reads/s
the mixed trial lasted about 9 seconds, versus roughly 43–54 seconds
at the stock rates. The table remains evidence for that fixed-count
workload, not a comparison under equal-duration load.

[`scale-workload.py`](../scripts/README.md#workload) now gives readers
and writers the same `--duration` window (default: 60 seconds).
Throughput counts only completions within the window; latency includes
in-flight calls that finish during drain. Final write tokens must still
converge. A six-second smoke test on the retained three-voter ZFS
controller used four readers and four writers capped at one call/s
each. It completed 186 reads and 24 writes in-window, plus four reads
during drain, and all final tokens converged. A separate controlled
test verified that writes completing after the deadline are excluded
from throughput but included in drain and convergence.

#### PostgreSQL last-login write A/B/A

Used `bench-pg-ha-poc`: three Juju controller machines running PoC
`e61b01df84` (`4.1-beta3.1`), backed by a three-member PostgreSQL
16.15 cluster. The same writable PostgreSQL primary was observed at
every trial boundary. The diagnostic agent used the same revision,
Go 1.27.4 and build tags, with only the synchronous
`UpdateLastModelLogin` call removed. Authentication, authorization,
and audit behavior were unchanged. Swapped only the controller agents
at the same tool version, then restored the original executable bytes.
The current PoC branch had newer commits and was not changed.

Each arm ran two read-only trials and two mixed trials on the same
4x4 deployment, using 60-second measurement windows and 16 readers.
Mixed trials added 16 writers capped at one call/s each. No profiling
or tracing was enabled.

| Workload | Last-login write | CLI reads/s | CLI status p95 (s) | Mean `Admin.Login` (ms) | Mean `FullStatus` (ms) | In-window writes/s |
|---|---|---:|---:|---:|---:|---:|
| Read-only | Normal before | 61.05–61.95 | 0.317–0.324 | 34.1 | 127.0 | — |
| Read-only | Skipped | 72.18–72.53 | 0.267–0.270 | 7.9 | 125.5 | — |
| Read-only | Normal restored | 72.22–75.55 | 0.266–0.274 | 17.6 | 108.8 | — |
| Mixed | Normal before | 41.73–41.98 | 0.544–0.552 | 67.2 | 157.8 | 16.00 |
| Mixed | Skipped | 49.03–51.12 | 0.458–0.495 | 10.1 | 145.4 | 16.00 |
| Mixed | Normal restored | 52.33–53.00 | 0.453–0.457 | 30.8 | 121.8 | 16.00 |

CLI columns show ranges across two trials; RPC means pool successful
requests across the three controllers and include activity outside the
timed CLI window. All 12 trials converged, and successful `SetConfigs`
RPC deltas matched write completions including drain. All four models'
last-login timestamps advanced in both normal arms and stayed unchanged
while the call was skipped. The exact original executable hash was
verified on all three controllers after restoration. The diagnostic
`go test -race ./apiserver/stateauthenticator` passed.

Skipping the write reduced measured login latency on PostgreSQL, but
did not establish an end-to-end status throughput gain: the restored
arm matched or exceeded the skipped arm, and `FullStatus` itself was
faster after restoration. All mixed trials sustained the configured
write cap, so this does not measure maximum write capacity. PostgreSQL
reported zero database deadlocks over these scrape windows; aggregate
rollbacks do not distinguish lock waits or Juju retries. Lock waits
were not sampled. An equal restart and warm-up before each arm would
help control for the drift between normal arms.

#### Dqlite last-login write A/B/A with 60-second windows

Repeated the comparison on `dqlite-ha-zfs-matched` using the same
60-second paired 4x4 workload as PostgreSQL: 16 readers and, in mixed
trials, 16 writers capped at one call/s each. Ran one read-only and
one mixed trial per arm for this quick rerun. Used the same archived
diagnostic and normal binaries from the fixed-count dqlite experiment
at `463510a07e`; swapped only controller agents without changing the
tool version (`4.1.0.4`). All three voters reported machine 1 as Raft
leader at every sampled trial boundary.

| Workload | Last-login write | CLI reads/s | CLI status p95 (s) | Mean `Admin.Login` (ms) | Mean `FullStatus` (ms) | In-window writes/s | Controller DB retryable failures / transaction requests |
|---|---|---:|---:|---:|---:|---:|---:|
| Read-only | Normal before | 72.28 | 0.428 | 113.7 | 31.4 | — | 28,342 / 83,769 |
| Read-only | Skipped | 105.52 | 0.199 | 13.4 | 43.4 | — | 0 / 115,452 |
| Read-only | Normal restored | 69.97 | 0.454 | 122.6 | 32.3 | — | 33,242 / 81,153 |
| Mixed | Normal before | 11.13 | 2.962 | 918.9 | 394.7 | 9.50 | 16,876 / 20,173 |
| Mixed | Skipped | 63.98 | 0.407 | 21.1 | 72.0 | 14.18 | 1 / 77,676 |
| Mixed | Normal restored | 10.25 | 3.572 | 979.5 | 412.6 | 10.02 | 13,646 / 19,487 |

All six trials converged, successful `SetConfigs` deltas matched write
completions including drain, and timestamps advanced on all four
models only in the normal arms. The original executable hash and voter
health were verified after restoration. RPC means and counters span
the scrapes before preflight and after convergence; retryable
failures count error events rather than failed logical transactions.

With the same 60-second window as PostgreSQL, the mixed dqlite run
still improved about sixfold in status throughput, and both login and
`FullStatus` sped up. PostgreSQL also showed faster login but no
demonstrated end-to-end status gain. Matched workload settings remove
the fixed-read-count timing difference; they do not make these
different builds and database deployments a controlled backend switch.
The dqlite rerun has one trial per cell and no matching non-HA
last-login A/B/A.

#### Stock dqlite slow-query capture (2026-12-15 UTC)

Ran stock Juju `4.1.0.4` (`463510a07e`, go-dqlite `v3.0.4`) with
last-login recording enabled on the retained three-voter ZFS HA
controller. Enabled `query-tracing-enabled=true` and set
`query-tracing-threshold=25ms`. Waited for the configuration-triggered
agent restarts and verified the stock executable on all three voters.
Captured a 30-second idle sample, then one 60-second paired 4x4 trial
each with 16 status readers and with 16 status readers plus 16 config
writers capped at one call/s each. Workload windows started at
16:16:34 UTC (read-only) and 16:17:56 UTC (mixed). The byte ranges from
each agent's `/var/log/juju/slow-query.log` bracket setup checks,
load, drain, and token convergence; they are not strictly limited to
the 60 seconds. Machine 0 was the Raft leader at all sampled
boundaries.

| Workload | Status/s | Config writes/s | CLI status p95 (s) | Mean `Admin.Login` (ms) | Mean `FullStatus` (ms) | Requests ≥25 ms | Slow p50 / p95 / p99 / max (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Idle | — | — | — | — | — | 0 | — |
| Read-only | 71.37 | — | 0.405 | 96.8 | 40.4 | 102 | 35 / 86 / 92 / 93 |
| Mixed | 10.52 | 10.28 | 3.688 | 899.5 | 425.3 | 26,221 | 40 / 62 / 94 / 174 |

| Mixed slow request family | Count | p50 (ms) | p95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|
| `model_last_login` upsert | 9,386 | 40 | 57 | 156 |
| `COMMIT` | 6,794 | 41 | 55 | 132 |
| `unit_state` update | 4,573 | 40 | 72 | 141 |
| `application_config` upsert | 2,279 | 40 | 79 | 142 |
| `relation_unit_setting` upsert | 1,638 | 39 | 74 | 174 |

Only nine mixed records came from the driver's query path; the other
26,212 came from its exec path. Last-login upserts accounted for 36%
of mixed records, and another 1,251 `COMMIT` records had
`UpdateLastModelLogin` on the stack. The read-only CLI arm still
generated last-login writes: 57 of its 102 records were those upserts,
27 were `BEGIN`, 13 were `COMMIT`, and five were reads.

These are individual dqlite protocol round trips, including network
and server wait, timed before the driver checks the result. They can
include failed attempts and retries, do not capture connection-pool
or retry-backoff time, and cannot be summed into end-to-end latency.
For example, the mixed login averaged 900 ms even though no logged
round trip exceeded 174 ms. The mixed per-controller log counts were
5,639, 6,333, and 14,249 (machines 0, 1, and 2); that is client-side
logging, not evidence that the followers executed those statements
locally. Any comparison needs the same threshold: p95 here is the
p95 **of logged requests**, not of all requests. Stack collection
and logging add overhead, though throughput was close to the prior
untraced stock trials.

Both trials converged, and all three healthy voters retained the
verified stock binary after restoring `false` / `1s`. Private
`stock-slow-queries/` artifacts contain the per-voter log slices,
byte offsets, snapshots, and workload receipts. The raw mixed capture
is about 251 MiB and contains SQL text and full stacks.

#### Where `FullStatus` spends time with last-login writes disabled

Reused the same diagnostic binaries, 4x4 deployments, and 60-second
workloads. Captured 30-second execution traces and CPU profiles on all
three Juju controllers in one read-only and one mixed trial per backend.
Ran the backends serially. The dqlite controllers were containers and
the PostgreSQL-backed controllers were VMs; the `FullStatus` facade
implementation was identical at the two source revisions. No global
PostgreSQL settings were changed.

| Backend | Workload | Mean `FullStatus` RPC (ms) | Network wait per traced status goroutine (ms) | Go running time per traced status goroutine (ms) |
|---|---|---:|---:|---:|
| dqlite | Read-only | 46.5 | 38.5 | 4.5 |
| dqlite | Mixed | 78.6 | 44.9 | 5.3 |
| PostgreSQL | Read-only | 342.1 | 302.4 | 7.8 |
| PostgreSQL | Mixed | 751.1 | 697.6 | 9.8 |

The RPC means cover the full before/after scrape window. The trace
means cover complete request goroutines that had a `FullStatus`
stack in the capture; they measure goroutine state, not CPU samples
or physical network RTT. The PostgreSQL trials were materially slower
than the earlier unprofiled runs, including outside the trace window
in the read-only trial. Treat these numbers as attribution of this
capture, not a reconstruction of the earlier 43 versus 125–145 ms
comparison.

PostgreSQL spent 343 of 359 goroutine-seconds of socket wait in
`GetApplicationAndUnitStatuses` in the read-only capture, and 345
of 357 in mixed load. Most was in `getUnitsStatuses` (260 and 302
goroutine-seconds); most of the rest was in `getApplicationsStatuses`
(83 and 43). These were waits for query replies, not connection
acquisition, `BEGIN`/`COMMIT`, or Go scheduling. Dqlite's waits were
spread across the query and transaction calls, with more connection
pool waiting under mixed load. In the two dqlite captures, the same
status method accounted for 12 of 118 and 7 of 83 goroutine-seconds
of socket wait.

Read-only `EXPLAIN (ANALYZE, BUFFERS)` against one PostgreSQL workload
schema confirmed a server-side cause: PostgreSQL JIT-compiled the
join-heavy status queries despite the tiny model. Two executions of
the **same prepared** unit-status statement took 342 and 306 ms, of
which 330 and 306 ms were JIT compilation. The second execution had
only 0.014 ms of planning time, so reusing the plan did not avoid
JIT compilation. With only `SET LOCAL jit = off`, the same prepared
statement executed in 0.186 ms. The application-status query
executed in about 40 ms with JIT and 0.191 ms without it. These are
server query times in a diagnostic session, not a measured JIT-off
`juju status` result. A workload-level JIT A/B is still pending.

All four workload trials converged. The exact normal binaries were
restored and verified on all six controller agents. Profiles, traces,
and PostgreSQL plans are in the private `status-profile-60s/` artifacts.

#### Targeted PostgreSQL `ANALYZE` corrects the status plans

Several inputs to the status joins had never been analyzed, including
small populated tables and empty tables for features unused in the
LXD model. The observed auto-analyze defaults were 50 changes plus
10% of table size. Ran `ANALYZE` on the 254 tables in one disposable
4x4 workload model schema, leaving the other models and global
settings unchanged. Repeated the same query plans in fresh sessions
with `jit=on` and `jit_above_cost=100000` both before and after.

| Default plan | Estimated rows before → after | Actual rows | Total plan cost before → after | Server execution before → after |
|---|---:|---:|---:|---:|
| Unit status, second execution of prepared query | 3,224,222,718,750 → 8 | 8 | 3,547,384,570,163 → 30.36 | 306.012 → 0.121 ms |
| Application status | 2,490 → 8 | 8 | 126,043.49 → 20.97 | 39.047 → 0.348 ms |

Neither plan invoked JIT after `ANALYZE`; their estimated costs had
fallen below the threshold without disabling it. This verifies the
effect for the two SQL queries in one model, not end-to-end status
throughput or a policy for when to refresh statistics. The before/after
plans and command receipts are in `status-profile-60s/analyze-one-model/`.

#### PostgreSQL workload rerun after analyzing all four models

Ran `ANALYZE` on the 1,016 tables across the four disposable workload
schemas (254 per model). Did not analyze the controller schema or
change global settings; JIT remained enabled. Repeated the workload
with the same timestamp-write-skipped agent, no profiling or tracing,
and two 60-second trials of each workload.

| PostgreSQL with last-login write skipped | Before `ANALYZE`: mean status/s | After `ANALYZE`: mean status/s | Mean `FullStatus` before → after (ms) | Config writes/s before → after |
|---|---:|---:|---:|---:|
| Read-only | 72.36 | 103.59 | 125.5 → 19.5 | — |
| Mixed | 50.08 | 62.92 | 145.4 → 26.2 | 16.00 → 16.00 |

Mean `Admin.Login` was similar before and after (7.9 → 8.1 ms
read-only, 10.1 → 9.3 ms mixed). All four trials converged, every
config write was accounted for, and the last-login timestamps stayed
unchanged during the diagnostic arm. The original controller agent
hash was then verified on all three machines. Raw results are in
`pg-status-after-analyze/`.

The after-`ANALYZE` PostgreSQL status rates are close to the matching
60-second dqlite diagnostic rates (105.52 read-only, 63.98 mixed),
while PostgreSQL held the full 16 config writes/s in the mixed run
versus 14.18 on dqlite. These are sequential benchmark comparisons
with different builds and deployments, not an isolated backend
switch. The before rates are from the earlier unprofiled PostgreSQL
A/B/A; the updated statistics remain in place.

#### Normal PostgreSQL PoC after `ANALYZE`

Reran two 60-second trials of each workload with the original agents
and last-login recording enabled. The pre-`ANALYZE` normal reference
is the restored arm of the earlier unprofiled A/B/A.

| Workload | Model statistics | Last-login write | Status calls/s | CLI status p95 (s) | Mean `Admin.Login` (ms) | Mean `FullStatus` (ms) | Config writes/s |
|---|---|---|---:|---:|---:|---:|---:|
| Read-only | Before `ANALYZE` | Normal restored | 73.88 | 0.270 | 17.6 | 108.8 | — |
| Read-only | After `ANALYZE` | Normal | 92.78 | 0.226 | 25.0 | 17.7 | — |
| Read-only | After `ANALYZE` | Skipped | 103.59 | 0.200 | 8.1 | 19.5 | — |
| Mixed | Before `ANALYZE` | Normal restored | 52.67 | 0.455 | 30.8 | 121.8 | 16.00 |
| Mixed | After `ANALYZE` | Normal | 66.08 | 0.399 | 32.6 | 23.3 | 16.00 |
| Mixed | After `ANALYZE` | Skipped | 62.92 | 0.430 | 9.3 | 26.2 | 16.00 |

Throughput and CLI p95 are means of the two trial values; RPC means
pool successful requests. All normal-agent trials converged, every
config write was accounted for, all four model timestamps advanced,
and the PostgreSQL primary was the same at all trial boundaries.
With statistics in place, the normal build sustained the write cap
and had lower `FullStatus` latency than before `ANALYZE`. Skipping the
write lowered login latency but did not improve mixed status
throughput in this sequential comparison. Receipts are in
`pg-status-after-analyze/analyzed-normal/`.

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

The [upstream breakout candidate](../UPSTREAM-CANDIDATES.md#charm-downloads-stall-on-an-existing-ha-controller-2026-12-14)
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
4. Complete: stock E2 HA paired profiling pilot and 10-minute idle
   baseline. Stock statement spans need an ownership fix before use
   for full attribution.
5. Next: E1 with its two transaction shapes and E5a's matched
   ZFS/ext4 comparison. Run the controlled RTT comparison separately
   on the stock HA deployment without changing storage.
6. Build the I2 diagnostic branch only for questions steps 2-5 leave
   open, then repeat E2. E4 and E5b follow only if still needed.
7. Complete: [PostgreSQL last-login write A/B/A](#postgresql-last-login-write-aba)
   and [dqlite rerun](#dqlite-last-login-write-aba-with-60-second-windows)
   with the same fixed-duration workload.
8. Complete: [stock dqlite slow-query capture](#stock-dqlite-slow-query-capture-2026-12-15-utc)
   and [normal PostgreSQL rerun after `ANALYZE`](#normal-postgresql-poc-after-analyze).
   The [planner-statistics follow-up](../stages/11-future-work.md#11-postgresql-planner-statistics)
   still needs an operational design.
