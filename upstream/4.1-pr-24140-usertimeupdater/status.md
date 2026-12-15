# usertimeupdater — review of juju/juju#24140

## Current state

- 2026-12-15: read-only review for the coordinator in
  `.worktrees/4.1-pr-24140-usertimeupdater`. The PR is Simon Richardson's
  `usertimeupdater` branch; this session is not its author or owner.
- Target: `juju/juju:4.1`; comparison base `360095d0cd`, live and checked-out
  head `6cbb96046d`, still open and review-required. This review did not
  change PR code, GitHub content, or other planning records. Concurrent
  local worktree edits, including a 1s default, were left untouched and
  were not used for QA.
- Pedram approved and left one unresolved, current inline suggestion.
  Martin plans to review after the break. Reported required tests passed.
- The matched HA benchmark is complete and included in the
  [draft top-level review comment](reply-login-batching.md). Keep 5s as
  the initial default and suggest bounded runtime configuration.
  [Prospective PR body](pr.md) is a reference only; no PR-body edit is
  proposed. The review comment has not been published.

## Working review inventory

Human feedback:

| Reviewer | Request and evidence | Disposition |
| --- | --- | --- |
| [Pedram](https://github.com/juju/juju/pull/24140#discussion_r4931334153) | Keep the snapshot on error; on success evict only matching timestamps. The state already returns no results on error and handles all entries on success. | Agree. Treat missing users/models as handled no-ops; an entry queued during the flush must survive it, including when its predecessor was skipped. |
| [Martin](https://github.com/juju/juju/pull/24140#issuecomment-7741614628) | Will review after the break; no action requested. | Do not imply urgency or resolution. |

[Van Cleef's review summary](https://github.com/juju/juju/pull/24140#pullrequestreview-6353014605):

| Item | Assessment and proposed disposition |
| --- | --- |
| W1: Name the batch API in the plural | Agree, or use distinct verbs for persistence vs. enqueueing when simplifying the interface. |
| W2: Guard the upsert against old writers | Keep monotonicity in the write if removing the Go read. The current read and write are in one serializable dqlite/SQLite transaction, so the claimed lost-update race is not established. Do not copy the raw `<` string comparison: the existing test exercises imported timestamps with offsets. |
| W3: Completion contract | Agree; `nil` means queued, not persisted. Document delay, retry, and loss on shutdown. |
| S1: Make `http-server-args` controller-only explicit | Reasonable if retaining the separate manifold. Prefer not to add a worker-graph node if no independent lifetime is needed. No evidence of a current startup failure. |
| S2: Final flush on shutdown | Document best-effort loss. Do not require a shutdown flush for a display timestamp; failed batches can make the loss exceed five seconds. Security/audit events are separate. |
| S3: Batch SQL | Agree on bounding work and avoiding per-pair statement overhead where possible. Login transaction count is the primary win; target exact pairs and avoid a cross-product history read. |
| S4: Real worker-to-database integration coverage | Agree; the API suite's synchronous stub bypasses the worker. Measure against live LXD/dqlite and consider an automated end-to-end regression. |
| S5: Empty state batch | A no-op is sensible if retaining the batch method; the service already short-circuits it. |
| S6: Normalize timestamps in the worker | Keep persistence precision at the service boundary. The worker compares the snapshot to its own untruncated values, not the persisted value. |
| Interval, metrics, and constructor suggestions | Suggest a bounded controller flush interval, applied live without dropping pending logins. Existing controller DB telemetry is aggregate; queue age, depth and flush metrics would let operators tune it. Don't refactor unrelated constructors for this review. |
| Positive observations | Keep coalescing, rollback, retry-safe bookkeeping, cancellation, and agent/login-error coverage. The import rename is useful but separable; authentication still succeeds on updater failure, but visible timestamp freshness changes. |

Additional findings from this review: the unbounded `IN` lists can hit the
bundled SQLite bind limit and wedge retries, and name-based queued entries
can be assigned to a replacement account. A 100-pair SQLite probe
loaded 10,000 rows from the independent model and user `IN` filters. The
real state test `TestGetUserByNameMultipleUsers` confirms name reuse.
Password and local macaroon authentication already load the user UUID;
the internal auth result currently discards it. First-time external users
may not have a controller UUID until post-authorization provisioning.

## Local QA

- At the exact head, the seven changed Go package suites and the audit
  suites passed with `go test -race -tags=dqlite,libsqlite3`. The
  12-second bounded race stress run had 36 completed runs without a
  failure; the outer timeout stopped the runner.
- Separate single-voter Ubuntu 24.04 LXD/ZFS deployments ran the exact
  merge base and PR head, both built with the same bundled dqlite. The
  installed agent SHA-256 matched the local build in each case.
- For each revision, ran three 50-command bursts of `juju status` at
  concurrency 16 against the same controller model as the same user.
  Baseline: 50 login-write transactions reached `COMMIT` per trial, with
  91–102 upsert attempts including retries. PR: one upsert and one
  transaction reaching `COMMIT` per trial. All 50 security events were
  present before the drain wait for every trial. The audit file did not
  grow for those read-only conversations, on either revision.
- The interval experiment uses a scratch copy of the exact PR source
  with one startup-only override, not a change to the review branch or
  a proposed controller setting. The experimental agent was verified
  on three healthy dqlite voters in separate LXD containers.
- Each 20s trial used 16 closed-loop `juju status` readers and a
  writer issuing up to four `juju model-config` calls/sec. The readers
  and writer used the same user across four empty models. SQL tracing
  was enabled. Ran 5s, 1s, 10s, then rechecked 5s; retried the second
  10s trial after discarding a rotated trace.

| Interval | Trials | Login-write txns reaching `COMMIT` per trial | Upsert attempts per trial | Status/sec | Status p95 | Config writes/sec | Config p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1s | 2 | 24–30 | 84–99 | 61.5–65.8 | 393–408 ms | 3.62 | 373–375 ms |
| 5s | 3 | 8–13 | 33–52 | 78.0–97.6 | 208–322 ms | 3.93–3.98 | 222–285 ms |
| 10s | 2 | 5 | 21–23 | 88.6–105.8 | 199–293 ms | 3.78–3.98 | 219–396 ms |

Each successful command had a matching login security event in the
aggregate node traces. No updater warnings were observed. Txn counts
exclude batches that only read existing timestamps and do not establish
commit durability. The 5s recheck yielded 8 write transactions, 96.58
status/sec, and a 207.5 ms status p95.

Keep 5s as the default: the 1s runs produced more write transactions
and were slower in this sample; 10s saved more writes but showed no clear
latency win. The sample is short, on one shared host, and not a
representative high-cardinality or charm scale test. Second precision
doesn't constrain the timer; it restarts after each flush, so the interval
isn't a freshness guarantee.

The reviewer wants to suggest a bounded controller-level interval so
operators can tune it without changing binaries. Keep 5s as the proposed
default. Apply changes within the worker so
they don't lose pending entries. Bound exact pairs per transaction
internally and acknowledge each successfully committed chunk; a larger
interval does not substitute for this bound. The current map only stores
the latest login, so sorting by its oldest timestamp is quiet-first. For
fairness, use age since the pair entered the queue, not since it was last
updated, if a priority rule becomes necessary.
Suggested worker signals: pending count, oldest pending age, and flush
duration, outcomes and counts. Existing DB latency and retryable-error
metrics include this worker but label only the DB namespace, not the
caller. Use slow-query logging briefly for attribution.

The [historical fixed-duration dqlite A/B/A](../../investigations/dqlite-ha-write-performance.md#dqlite-last-login-write-aba-with-60-second-windows)
is the relevant baseline for contention. On three ZFS-backed voters at
`463510a07e`, 16 concurrent `status` readers and 16 application `config`
writers (one call/sec per writer) ran for 60s on a 4x4 source/sink
deployment. Stock before/after ranged 10.25–11.13 status/sec,
2.962–3.572s status p95, and 9.50–10.02 config writes/sec. Skipping the
timestamp write yielded 63.98 status/sec, 0.407s status p95, and 14.18
config writes/sec. One mixed trial per arm; this isolates the synchronous
write, but it does not measure this PR. Application config also drives
hooks and relations, unlike the interval experiment's single
`model-config` writer across empty models.

### Matched 4x4 HA replay (2026-12-15)

- Used the prospective QA recipe's pinned charms (source revision 6,
  sink revision 7), with the exact PR merge base and PR head plus the
  same test-only startup interval override. Kept the same four models,
  16 containers, and three ZFS-backed LXD voters. Verified the running
  machine agents by SHA-256 after each rolling restart. Timed runs had
  SQL and slow-query tracing off.
- Ran baseline, 5s, 1s, 10s and then 10s, 1s, 5s, baseline. Each arm ran a
  60s read-only trial with 16 `status` readers, then a 60s mixed trial
  with 16 readers and 16 concurrent `config` writers capped at one
  call/sec each. All 16 trials converged. The `SetConfigs` counts matched
  successful config calls including drain. Leadership was stable at the
  boundaries of each trial but moved between some arms; the host was
  shared. This is a crossover on one deployment, not 16 independent
  deployments.

| Arm | Mixed status/sec | Status p95 | Config writes/sec | Config p95 | Mean `Admin.Login` | Controller DB retryable error events |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unpatched | 10.70–12.58 | 2.873–3.328s | 10.25–11.27 | 3.065–3.393s | 800–917 ms | 15,185–16,404 |
| 1s | 63.77–69.10 | 0.384–0.425s | 15.20–15.35 | 1.003–1.271s | 24–27 ms | 103–128 |
| 5s | 64.77–67.45 | 0.414–0.420s | 15.02–15.23 | 1.196–1.308s | 25–26 ms | 1–13 |
| 10s | 66.43–67.53 | 0.389–0.403s | 14.77–14.78 | 1.389–1.545s | 25–26 ms | 2–3 |

| Arm | Read-only status/sec | Status p95 | Mean `Admin.Login` | Controller DB retryable error events |
| --- | ---: | ---: | ---: | ---: |
| Unpatched | 88.75–94.22 | 292–328 ms | 65–75 ms | 22,797–24,107 |
| 1s | 104.38–108.22 | 188–197 ms | 14–15 ms | 7–37 |
| 5s | 105.92–109.85 | 189–195 ms | 13–14 ms | 1–5 |
| 10s | 106.58–108.13 | 187–190 ms | 14 ms | 0 |

CLI rates use the 60s window, and CLI p95 includes calls completing
during drain. RPC means, error counters, and CPU include preflight and
settling. Login RPC metrics include agent traffic. Controller DB retryable
events are neither operation failures nor a count of the worker's own
retries; model DB errors also remained under mixed load. Count
`juju_db_errors_total{namespace="controller",error="dqlite-retryable-error"}`,
not raw `juju_db_txn_retries_total`, which includes initial attempts.

Read-only aggregate controller-agent CPU fell from 3.05–3.25 cores to
2.60–2.66 while completing more status calls. Mixed aggregate CPU rose
from 2.43–2.54 to 3.42–3.56 cores while completing much more work. As a
coarse denominator, controller-agent CPU per completed CLI call fell
from 125–133 ms to 49–51 ms in mixed trials. These are aggregate costs
including background work, not measurements of CPU spent on each call.
The reduced login latency and retryable errors show that the throughput
gain was not just hidden worker time.

A nonempty flush still opens a transaction and reads models, users,
and existing timestamps before it can skip unchanged rows. Faster
cadence can therefore create more contention even with few actual
writes. The 1s arm did see more controller DB retryable events in both
orders, but status p95 did not show the earlier twofold difference, with
or without external app writes. Keep 5s as the default; these tests
don't establish an optimal cadence.

Replayed the earlier 20s light workload on four new empty models, with
the 4x4 charms idle in the same HA deployment. Each interval got one
trial with SQL tracing on and one off, reversing trace order at 10s.
The leader was stable within each pair but changed between intervals.
All security event counts matched successful calls. Status p95 was
193 ms off / 201 ms on at 1s, and 202 ms off / 200 ms on at 10s.
Tracing observed 23 login-write transactions reaching `COMMIT` at 1s
versus 5 at 10s. The extra write transactions are reproducible; the
large latency gap isn't, even with SQL tracing. We didn't identify the
cause of the earlier gap.

The three earlier QA controllers and their dedicated LXD project were
removed after their runs. The matched HA controller and its dedicated
LXD project were also removed after restoring the logging configuration.
The benchmark script, raw CLI operations, per-voter metrics snapshots,
and tracing comparison are in the session's `qa-pr24140/ha-compare/`
directory. Scratch builds and QA client data were removed.
