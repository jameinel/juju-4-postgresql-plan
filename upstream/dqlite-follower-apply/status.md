# dqlite-follower-apply

## Current state (2026-12-30 UTC)

- Owner/session: `70849323-c253-4da2-ab1c-4bc3dd8d7378`, continuing the
  user-directed canonical/dqlite breakout from session
  `9140050b-3426-4935-a09a-547bdd82a72e`.
- Target repository: canonical/dqlite (C library; Juju pins
  `TAG_DQLITE=v1.18.8` in `scripts/dqlite/scripts/env.sh:69`)
- Branch: `follower-apply`, tracking `origin/main`
- Worktree:
  `/home/jameinel/dev/go/src/github.com/juju/juju/.worktrees/dqlite-follower-apply`
  (worktree of `~/dev/go/src/github.com/canonical/dqlite`)
- Base: `15a911c0c43cff9cf6c915d292243e08c3eeef95` (observed 2026-12-18)
- Published and local head: `04e4416d71ceb487667af9335b483b115e5ce0e2`
  (coverage tests; pushed 2026-12-19 UTC)
- Upstream `main` remains at `15a911c`; the branch is four commits ahead
  and none behind as of 2026-12-30.
- Issue: [canonical/dqlite#939](https://github.com/canonical/dqlite/issues/939),
  filed 2026-12-18T17:22Z by @jameinel with approval. Body is
  [issue.md](issue.md) from "## Summary" on, with paragraphs unwrapped
  for GitHub rendering; published body verified identical. No
  maintainer response yet.
- PR: [canonical/dqlite#940](https://github.com/canonical/dqlite/pull/940);
  the local [description](pr.md) matches the published body.
- Review: no human reviews or inline threads as of 2026-12-30; GitHub
  reports review required. Codecov reports 92.93% patch coverage, 33
  missing lines, and a missing base report on `04e4416`. Both Codecov
  checks pass. The [coverage response](https://github.com/canonical/dqlite/pull/940#issuecomment-8234831140)
  was published and verified on 2026-12-30; its local text is
  [reply-coverage.md](reply-coverage.md).
- CI: the Ubuntu 24.04 GCC job failed at its test step on `04e4416`; its
  job log returned no content when checked on 2026-12-23, so the failing
  test and cause are unknown. All other reported checks passed. GitHub
  reports the PR as blocked.
- Crash: a single-voter Juju workload using the patched agent exited with
  SIGSEGV on 2026-12-19 at 00:37:31 UTC. There was no traceback or
  recoverable crash report in the checked locations. Checkpoint warnings
  preceded the crash, but its cause and relationship to this patch are
  unknown; the new tests do not reproduce or fix it.
- Rollback investigation: a gateway test held the checkpoint lock and
  reproduced the `checkpoint in progress` rollback
  rejection. The SQLite write transaction remains open until rollback is
  retried. The same test passed 20 iterations under AddressSanitizer on
  both the patched tree and unpatched base `15a911c`, so this behavior
  predates the PR. A separate Go reproduction with go-dqlite v3.0.4,
  Go 1.27.5, and a one-connection `database/sql` pool confirms that the
  failed rollback returns the connection to the pool with its transaction
  open: the next `BEGIN` fails and a query sees the uncommitted row. This
  passes with the installed dqlite 1.18.8 library and the patched library.
  It forces the lock rather than running a real checkpoint; actual connection
  reuse by Juju and any connection to the SIGSEGV remain unverified. A
  proposed C regression test expecting rollback success after unlock fails
  on unpatched base `15a911c` with `SQLITE_BUSY`. Neither test is in the PR
  branch. Both C tests are in the separate published
  [canonical/dqlite#941](https://github.com/canonical/dqlite/issues/941)
  and its [local text](issue-checkpoint-rollback.md).
- Validation: the isolated original unit suite passed 360 tests with four
  skipped; both new tests passed, and all 57 VFS-extra tests passed with
  AddressSanitizer and again in the normal build. The gateway test also
  passed in the normal build; changed-line formatting, spelling and diff
  whitespace checks passed. Full-suite rerun was deferred because another
  benchmark was active on the shared host.
- Next actions: investigate or rerun the failed CI job, obtain human review,
  and follow up on canonical/dqlite#941 separately. Investigate the crash
  with an agreed capture strategy.

## Scope

On every committed transaction it did not originate, a dqlite node opens
a new SQLite connection in `apply_frames` (`src/fsm.c`). The open hook's
`PRAGMA synchronous=OFF` forces a full schema parse. Followers do this on
the Raft loop thread before acknowledging new entries, which puts it on
the commit path of every write in HA. Fix this in dqlite so a follower
apply does not open a connection or parse the schema per commit.

Out of scope: Raft ack-before-apply; reducing Juju's per-hook write
transactions (a separate, legitimate Juju improvement).

## Prerequisites

None.

## Approved behavior

- The user asked for an upstream issue analysis, then at least a
  proof-of-concept fix, or a robust fix if it is not much harder.
- The fix belongs in upstream dqlite. go-dqlite is only the binding and
  Juju has no hook into the apply path.

## Acceptance criteria

- A follower apply does not open a SQLite connection or parse the schema
  per commit. Connections are opened only to create a database on first
  apply or to checkpoint at the threshold.
- Correct across checkpoint, snapshot and restore, `delete_database`,
  leadership change and busy apply (deferred apply on `RAFT_BUSY`, #803).
- Existing dqlite unit and integration tests pass. A deterministic
  regression test covers the no-connection follower apply.
- Juju 1- and 3-node A/B with the fix, only when the user allows major
  benchmarks.

## Decisions

- 2026-12-18: Fix upstream in dqlite rather than go-dqlite or Juju.
- 2026-12-18: Prefer the connectionless follower apply (issue option 1)
  over a persistent follower connection (about 1 MB of parsed schema per
  Juju model DB per node) or changing the open hook for all connections.

## Implementation handoff (2026-12-18)

The fix will continue in a separate session. Line numbers are at base
`15a911c`.

### Build and test

The README build steps, with bundled raft on by default:

```sh
sudo apt install autoconf automake libtool   # needs user approval
cd /home/jameinel/dev/go/src/github.com/juju/juju/.worktrees/dqlite-follower-apply
autoreconf -i && ./configure --enable-debug
nice make -j4 && nice make -j4 check
```

Targets from `check_PROGRAMS`: `unit-test`, `integration-test` and the
`raft-core-*` and `raft-uv-*` programs. The host is shared; keep the
`nice` prefix and a modest `-j`.

### Code map

- `src/fsm.c:43` `apply_frames`:
  - L56-66 reuses `db->active_leader->conn`, or else calls `db__open`
    (L61).
  - L80 calls `VfsApply`; L83 maps `SQLITE_BUSY` to `RAFT_BUSY`, which
    feeds the deferred apply from #803.
  - L87-90 closes the connection.
- Other users of a fresh connection: `restoreDatabase` (L325 open, then
  `VfsRestore` and `quick_check`) and `snapshotDatabase` (L360). They
  are less frequent; leave them alone unless trivial.
- `src/vfs.c`:
  - Lookup and lifetime:
    - `vfsDatabaseLookup` (L821) is a linear strcmp search over
      `struct vfs` (L757).
    - `vfsDeleteDatabase` (L848) frees the `vfsDatabase` and calls
      `delete_hook` (L856). Do not cache a `vfsDatabase *` in
      `struct db` without invalidating it there. Lookup by name per
      apply is safe and cheap next to the parse.
  - `vfsOpenHook` (L2551; pragma L2566; registered L2625):
    - Runs `synchronous=OFF` on every connection.
    - When `n_pages == 0`, it also sets page size and WAL mode and runs
      `BEGIN IMMEDIATE; ROLLBACK`.
  - `vfsInvalidateWalIndexHeader` is at L2882.
  - `VfsApply` (L2907-2977):
    - Takes `f->database` from `SQLITE_FCNTL_FILE_POINTER`.
    - On a non-POLLED file, it takes `VFS__WAL_WRITE_LOCK` with
      `vfsShmLock` (mutex-protected).
    - Starts the WAL header if the page size is 0.
    - Calls `vfsWalAppend` and computes `checkpoint` from
      `checkpoint_threshold`.
    - Invalidates the WAL-index header if `shm.size > 0`, then unlocks.
    - Calls `vfsCheckpoint` (L3010) if a checkpoint is due. Only that
      step needs a real connection.
  - `src/vfs.h:43` declares `VfsApply` and L49 `VfsCheckpoint`.
- `src/db.h`/`src/db.c`:
  - `db__open` is at `db.c:57-71`.
  - `db->vfs` is the `sqlite3_vfs *`.
  - The `db__close` comment about a "follower connection" is stale.

### Proposed change (issue option 1)

1. Factor the non-POLLED lock/append/invalidate/unlock core of
   `VfsApply` into a helper on `struct vfsDatabase *`.
2. Add an API that applies by name, for example
   `VfsApplyFollower(sqlite3_vfs *, const char *filename, tx,
   bool *checkpoint)`.
   - Return `SQLITE_NOTFOUND` when the database does not exist yet.
   - Return the `checkpoint` flag instead of checkpointing.
3. In `apply_frames`, use the leader connection when one exists.
   Otherwise:
   - call the new API;
   - on `SQLITE_NOTFOUND`, fall back to `db__open` plus `VfsApply`, so
     the open hook initializes the new database;
   - when a checkpoint is due, open a temporary connection and call
     `VfsCheckpoint`.
4. Keep the `SQLITE_BUSY` to `RAFT_BUSY` mapping.

### Points to verify

- Nothing else in the follower path depends on the connection having
  been opened, for example shm region allocation (`shm.size == 0`
  skips invalidation) or the n_pages==0 initialization.
- Behavior when a node holds reader connections, such as a former
  leader.
- Whether #747's multithreaded mode limits touching `vfsDatabase`/`shm`
  without a connection. Expected not: `VfsApply` already does this
  through `f->database`.

### Tests

- `test/unit/test_vfs_extra.c` has a two-VFS leader/follower fixture
  (`setUp` around L31; macros `OPEN` L79, `APPLY` L159,
  `CHECKPOINT_FRESH` L201). Model new cases on
  `firstApplyOnDifferentVfs` (L688), `secondApplyOnDifferentVfs` (L717)
  and `applyOnDifferentVfsCheckpointReclaimsSpace` (L946).
- Cover:
  - follower apply with no connection;
  - first apply creating the database;
  - the checkpoint threshold;
  - readers on the follower seeing the data;
  - `SQLITE_BUSY` while another connection holds the WAL write lock.
- A deterministic "no connection opened" assertion could count opens
  with a test `sqlite3_auto_extension`. Also consider
  `test/integration/test_fsm.c`.

### Reproducer and later steps

- The reproducer `synthetic_parse.py` is embedded in [issue.md](issue.md).
  Micro-time before and after if useful.
- A Juju A/B needs Juju built against the patched dqlite
  (`TAG_DQLITE` in `scripts/dqlite/scripts/env.sh:69`). Run it only
  with user permission.
- The fork (`jameinel/dqlite`), push and PR each need explicit approval.
  Prepare `pr.md` beside this file and reference canonical/dqlite#939.

## Evidence

- [BENCHMARKS.md](../../BENCHMARKS.md) dummy-load table (2026-12-16–17):
  dqlite 1 node about 50 hops/s; 3 nodes plateau near 10 hops/s.
- [stages/10-ha.md](../../stages/10-ha.md#single-controller-split-baseline-2026-12-10-utc)
  16-model split config writes at 16 clients: dqlite 52.22 → 5.35
  writes/s (−90%); PostgreSQL 86.68 → 79.74 (3 controllers, one
  server) → 71.84 (plus sync standby and replica), −17% in total.
- [investigations/dqlite-ha-write-performance.md](../../investigations/dqlite-ha-write-performance.md):
  follower busiest thread 67–83% CPU vs leader 17–18%; SQLite parser
  leaf functions hot on followers; commit p50 48–49 ms; over half of
  transaction attempts failed.
- Session measurements (SQLite 3.46.1, glibc): open + pragma + close is
  about 1.0 ms for Juju's controller schema and about 2.9 ms for its
  model schema; about 0.015 ms without the pragma; under 1 µs for the
  pragma on an open connection. A parsed model schema uses about
  0.96 MB of schema heap. A synthetic schema with 500 tables (2,000
  objects) costs 2.75 ms per open.
- History: v1.9–v1.18.0 opened a connection per apply on every node in
  `maybeCheckpoint`. canonical/dqlite#783 (v1.18.2) moved it to
  followers only.
- No existing dqlite issue or PR covers this (checked 2026-12-18).
