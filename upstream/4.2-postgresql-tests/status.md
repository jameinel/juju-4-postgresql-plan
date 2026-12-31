# 4.2-postgresql-tests

[Integration plan](../4.1-postgresql-tests/integration-plan.md) |
[H3 contract](../4.1-postgresql-tests/h3-plan.md) |
[4.1 history](../4.1-postgresql-tests/status.md) |
[Dashboard](../../UPSTREAM-PLAN.md)

## Current state and next actions

**2026-12-31.** Owner is session `62af6ae5-c490-4814-81cb-fc81265c7ff4`, at
the user's direction. The goal is to align this branch with the PoC's move to
4.2. The user chose to rebuild it on juju/juju#23907 from the PoC's working
generator, driver fixes and suite harness.

- **Implemented, validated and pushed; no PR yet.** The user approved the push
  to `jameinel/juju` on 2026-12-31. Worktree
  `../4.2-postgresql-tests`, branch head `c757ef72ce`, based on
  juju/juju#23907 at `57fb7bba0f` (still its head on this date). Tag
  `backup/4.2-postgresql-tests-20261230` keeps the replaced head `6e06052e2f`.

  | Commit | Content |
  | --- | --- |
  | `80a83fa85f` | Backend selection |
  | `69c5dfba95` | pgx test driver and PostgreSQL schema bookkeeping |
  | `b554ba37f7` | `pgschemagen` and the generated schemas |
  | `628f4f4cc0` | PostgreSQL in the shared suites; schema lifecycle |
  | `d23818f9fa` | Failing-statement log, `pgknownfailures` and its list |
  | `c757ef72ce` | Change stream shutdown fix (PoC `6a13139d49`) |

- **Next.** Wait for the prerequisites in [How to merge this](#how-to-merge-this).
  Then rebase onto `main`, remove the placeholder rewriting, split the branch,
  revalidate, and ask the user to approve each PR. [`pr.md`](pr.md) describes
  the whole branch and has to be split too.
- **Not in these PRs.** The empty-`IN` caller changes (X2, H3.1, 182 tests) go
  in a separate PR (user, 2026-12-31).
- **Size.** 14,594 generated SQL lines and 6,896 written ones: generator 2,482,
  driver and schema lifecycle 937, known-failure tool 586, tests 2,237, and the
  rest suites, configuration and documentation. No domain query changes.
- **When X29 (juju/juju#24180), X16 (juju/juju#24182) or the duplicate foreign
  key fix (juju/juju#24183) lands,** rebase and delete the overrides that
  generation rejects.

## How to merge this

Direction from the user, 2026-12-31. The branch itself is not split yet.

**Agreed**

- Split the branch when it is time to merge. The driver and generator need
  careful review; the generated schemas do not, so they go in their own PR.
  The PRs can be open at the same time, so that reviewers can see what the
  generator produces.
- Wait for juju/juju#23907, juju/juju#24054 and canonical/sqlair#195. The last
  two remove the placeholder rewriting (`rewrite.go` and its test, 287 lines).
  That also needs a SQLair release and Juju to use it.

**Proposed split**

| PR | Content | Lines added |
| --- | --- | --- |
| 1. Driver and generator | Commits 1 and 2, `pgschemagen`, the seven overrides and `domain/schema/AGENTS.md` | About 4,800, or 4,500 without the rewriting |
| 2. Generated schemas | The SQL files, the constructors that embed them, the test that they are current, and the comparison with the dqlite schemas | 14,594 generated, about 440 written |
| 3. Shared suites | Commit 4, the failing-statement log from commit 5, and the change stream fix | About 950 |

- PR 1 works without PR 2. In a scratch worktree at `b554ba37f7` without the
  generated files and constructors, the generator builds and only
  `TestGeneratedFilesAreCurrent` fails, which moves to PR 2. Regenerating from
  the overrides gave files identical to the committed ones.
- To review PR 2, run `go generate ./domain/schema` and check that nothing
  changes.
- PR 2 goes out of date when the dqlite schema changes on `main`. Regenerate it
  just before merging. After that, every schema PR must include the
  regenerated files.
- The branches are on a fork, so until PR 1 lands, PRs 2 and 3 also show the
  commits that they build on.

**Known-failure tool: probably dropped**

The user would probably prefer to have no known failures than a tool to manage
them, and wants to understand the tool before deciding. Proposal:

- Leave `scripts/pgknownfailures` (742 lines with its test) out of the PRs.
  At zero failures, the exit status of `go test` says the same. Until then,
  use it from this branch to separate new failures from known ones.
- Keep the failing-statement log (`tracer.go`). It stays useful at zero:
  without it, many failures say only "current transaction is aborted".
- **Open:** merge PR 3 before the failures reach zero, or after? Proposal:
  before, because PostgreSQL is opt-in and each fix can then be checked on it.
  Add the CI check only at zero.

## Decisions (user, 2026-12-30)

- Keep the seven schema overrides, each commented, with a way to tell when it
  can go. Each needs its own upstream breakout.
- The portable test fixes from the PoC (about 80 commits, in
  `pg-poc-4.2/05-queries..06-test-harness`) go on a separate branch. It is
  not started or claimed.
- Several test runs can share one server. Each creates and cleans up its own
  schemas, with a limit on simultaneous schema changes.
- Add no skips. Known failures must be recorded so that developers do not
  have to reassess them.

These replace parts of the 4.1 contract: overrides are temporary rather than
excluded, `pgschemagen -raw` replaces the checked-in `-auto.sql` files, and
abandoned schemas are swept, which H4 and the H3 contract had ruled out.

## Design

**Overrides.** Each records `# Reason:` and `# Remove-when:`. Generation fails
once the overridden SQL is gone, so an override cannot outlive its defect.

| Override | Breakout |
| --- | --- |
| controller `0080-model`, model `0140-secret`, model `0290-agent-version` | [X29](../../UPSTREAM-CANDIDATES.md#x29-joins-without-a-predicate) |
| controller `0210-model-last-login` | [X16](../../UPSTREAM-CANDIDATES.md#x16-v_user_last_login) |
| model `0050-model` | [X25](../../UPSTREAM-CANDIDATES.md#x25-allocate_public_ip) |
| model `0160-constraint` | [X31](../../UPSTREAM-CANDIDATES.md#x31-constraint-order) |
| model `0360-cross-model-relation` | [Duplicate foreign key name](../../UPSTREAM-CANDIDATES.md#duplicate-foreign-key-name) |

**Schema ownership.** Each test process holds a session advisory lock on a
random key, and the key is part of its schema names
(`juju-pgtest-<key>-<n>`). The server releases the lock when the process ends,
so the next process can recognize and drop abandoned schemas. This works
across hosts. If a live process loses its connection, it takes the lock again
on its next operation; a process starting in that gap could drop its schemas.

**Throttle.** Applying a model schema takes 3,623 server locks and dropping it
4,624; the controller schema takes 1,332 and 1,517. Advisory locks shared by
all test processes allow one schema change for each 10,000 entries in the
server's lock table, and at least one.

**`SQLiteOnly`.** Suites that test dqlite itself, or SQLite's own schemas and
catalog, stay on the compiled backend when PostgreSQL is selected. They are
not skipped. Used by `core/database/schema`, `domain/schema`, `dbaccessor`,
`dbrepl`, `dbreplaccessor`, `upgradedatabase` and the dqlite tracer test.

**For PoC reconciliation.** The schema-change lock here covers one PostgreSQL
schema, because one lock per database slows parallel tests. The PoC's D53
deliberately uses one production lock per database; this must not replace it.

## Known failures and their breakouts

`scripts/pgknownfailures/causes.go` names each cause by a slug, because the
upstream repository must not refer to this plan. A test can have several
causes. Counts are failing tests in the final sweep of 2026-12-30.

| Slug | Tests | Finding |
| --- | --- | --- |
| `unquoted-user` | 528 | X8, ready: [one PR for every reference](../../UPSTREAM-CANDIDATES.md#x8-unquoted-user) (user, 2026-12-31) |
| `ignored-constraint-error` | 467 | X18 |
| `sqlite-datetime` | 225 | X7 |
| `empty-in` | 182 | X2 (H3.1) |
| `group-by` | 56 | X16, in secret queries and a storage view |
| `insert-or`, `ifnull`, `sqlite-string-function` | 43, 23, 4 | X7 |
| `sqlite-catalog` | 39 | Mostly tests. Production uses `PRAGMA defer_foreign_keys` in model import and recovery (X21, D40) |
| `ambiguous-upsert-column` | 17 | X4 in relation and model config state; X5 in `SetLastLogTransferTime` |
| `nullable-primary-key` | 5 | U15, juju/juju#23723 |
| `time-precision`, `integer-for-boolean`, `integer-for-timestamp`, `sqlite-error-text`, `upsert-without-target`, `sqlite-trigger`, `double-quoted-string`, `string-for-integer`, `row-order`, `blob-literal`, `nul-in-text`, `untyped-argument`, `time-range` | 58, 26, 15, 12, 11, 9, 5, 3, 3, 2, 2, 2, 1 | Portable test fixes, on their own branch. `integer-for-boolean` also covers production upgrade step 1 |

**Reaching zero.** Nearly every failing test has one known cause, so each fix
clears its own group. Computed from the first sweep of 2026-12-30 (1,724
failures):

| After fixing, in this order | Failures left |
| --- | --- |
| X18, ignored constraint errors | 1,257 |
| X8, unquoted `user` | 736 |
| X7, SQLite functions and `INSERT OR` | 448 |
| X2, empty `IN ()` | 266 |
| X16 and U19, `GROUP BY` (U19 is juju/juju#24181) | 210 |
| X4 and X5, upserts | 193 |
| U15, juju/juju#23723 | 188 |
| Portable test fixes | 39 |
| `PRAGMA` and other SQLite catalog use | 0 |

- These are lower bounds. A test stops at its first error, so a fix can reveal
  another failure, and two packages stop before all their tests run.
- A trial of X8 on 2026-12-31 showed this. In the packages it affects,
  failures fell from 590 to 207, and it exposed two larger groups: an
  ambiguous `disabled` in the `user_authentication` upsert (X4, 41 tests) and
  `NOT IN ()` when deleting cloud regions (X2, about 80 tests). The table
  understates X4 and X2.
- The PoC shows that zero is reachable: its 4.2 stack passes the same sweep of
  362 packages on PostgreSQL and dqlite
  ([evidence](../../stages/06-test-harness.md#on-42)). That sweep leaves out
  model import and recovery. Three of those packages were not run on
  PostgreSQL, because their SQL is out of the PoC's scope (D40).
- Zero therefore needs a decision for model import and recovery: make their
  deferred foreign keys portable (X21), or keep those suites on SQLite.

For the coordinator:

- **X18 is the best first fix.** One statement, the net node insert in
  `ensureFutureUnitNetNode` (`domain/application/state/unitstate.go`), fails
  at least 377 tests; 359 of them have no other known cause.
- **X8 also gives wrong results without an error.** PostgreSQL reads
  `FROM user` as the current role, so `SELECT COUNT(*) FROM user` returns 1.
- **Two packages stop early.** In `internal/changestream/stream` and
  `internal/worker/backup`, the `DATETIME('now')` failure (X7) stops the
  worker and the test waits until the package timeout. Their later tests do
  not run, so more failures may appear once X7 is fixed.

## Validation (2026-12-30)

The full runs used head `40e782b5c3`. The current head differs from it only in
`scripts/pgknownfailures/main.go`, its test, and `CONTRIBUTING.md`. That
package's tests and lint, and `go build ./...`, were rerun on `c757ef72ce` and
pass. All test runs used `-race`.

- **SQLite:** 529 packages, 425 of them with tests; all passed (4m33s).
- **Real dqlite 1.18.8:** 253 packages with tests; all passed (2m52s).
- **PostgreSQL 16.15:** 126 packages, `-p 8 -timeout 20m`, 29m45s. 3,665 tests
  passed, 1,723 failed for known causes and none for a new cause, as grouped by
  the corrected tool. There were no data races. `internal/changestream/stream`
  and `internal/worker/backup` stopped at the timeout.
- **Between the two PostgreSQL sweeps,** one test changed.
  `TestWatchMachineContainerLifeInitMachine` in `domain/machine` failed in the
  first and passed in the second, because it can finish before the change
  stream worker reaches `DATETIME('now')`. Tests with the `sqlite-datetime`
  cause can therefore pass or fail from run to run.
- **Each commit separately:** `go build ./...`, `go vet` and focused SQLite
  tests pass. The PostgreSQL tests that commits 2 and 3 add pass. Other suites
  in `domain/schema` and `core/database/schema` reject PostgreSQL until
  commit 4, by design.
- **Change stream fix:** its regression test fails without the fix and passed
  20 times with it.
- **Schema cleanup:** a package that stopped at its timeout left one schema,
  and the next PostgreSQL test process dropped it.
- **Static checks:** `golangci-lint`, `txncheck`, import order,
  `go mod tidy -diff` and the generation check are clean.
- **Not tested:** a PostgreSQL server with stock settings. The server used has
  a larger lock table, so the throttle allowed five schema changes at once; a
  stock server allows one.

## PoC generator probe (2026-12-30)

Question: can the PoC's generator and suite harness run against stock SQL,
without the PoC's schema and query fixes? The probe used a scratch worktree,
now removed. Nothing from it was committed.

- **Generation.** The Stage 4 generator (`04bb546b4c`) on `c4dc482eb9` stops
  only at the eight stock `STRFTIME('%Y-%m-%d %H:%M:%f', 'NOW')` defaults.
  With that one call translated to `statement_timestamp()`, it generates both
  namespaces and all seven override diffs still apply.
- **Without overrides.** The output does not load. PostgreSQL rejects the
  joins without a predicate, the `v_user_last_login` bare column and
  `ctag.rowid`; most later model errors follow from those.
- **Domain suite.** The tree was `pg-poc-4.2/06-test-harness` with the Stage 5
  and D56 production changes reverted to Stage 3, so raw placeholders were
  already numbered and the sqlair fork was pinned. On PostgreSQL 16.15,
  `go test -p 3` without `-race`, 121 packages took 19m19s: 50 packages passed
  and 71 failed; 4,502 tests passed, 1,449 failed and 111 skipped, counting
  parent tests. No test schemas were left behind.
- **Failure causes.** Of 1,331 leaf failures, the first PostgreSQL error was
  unquoted `user` (X8) in 464 and an already aborted transaction in 489, whose
  original cause was not traced. The rest are mostly `GROUP BY` bare columns,
  `DATETIME`, `IFNULL`, `INSTR` and `PRAGMA`.
- **Limits.** `domain/application`, `domain/modelimport`, `domain/recovery`
  and `domain/lease` used Stage 3 tests, without the Stage 6 portable
  fixtures, so their failures are overstated. Some remaining Stage 6 tests
  expect Stage 5 behavior. `to_v4_2_0/deltas_test.go` was removed because it
  did not compile. SQLite and dqlite were not run.

## State at the 2026-12-07 transfer

User-directed transfer on 2026-12-07 to session
`4b0c0c9d-3004-473a-8657-65da19cad31b`. Branch
`4.2-postgresql-tests`, worktree `../4.2-postgresql-tests`, targets upstream
`main` (4.2). Its clean local HEAD is
`6e06052e2f36a5ee948ec231c3452c78e77d968d`, identical to the clean
`4.1-postgresql-tests` worktree and its published fork branch. No cherry-pick
or rebase was needed for this transfer. The 4.2 branch is not published.
No open PR for the 4.1 harness branch was found on 2026-12-07.

The existing head is based on `upstream/main` at
`28aeff9d70747e39d25a14b076ebd5c508bc7cdb`, as last fetched locally; refresh
the target before subsequent integration. It carries ordered sources
`7c6760375c` and layout `a73d562045` as prerequisites. The 4.1 branch is
superseded for this work, but its local worktree, branch and published ref
are retained. The [4.1 record](../4.1-postgresql-tests/status.md) preserves
the detailed design and revision-specific evidence.

- H1 and H2 are implemented; H3a needs its source audit refreshed, H3b
  translation is partial, and H3c full-schema acceptance is incomplete.
- H2.1 sqlair adoption and H3.1 empty-collection handling gate affected H4
  acceptance. H4 shared-suite enablement, CI and full job timing remain
  incomplete. Earlier focused tests do not establish these gates.
- Continue H3 against the 4.2 source and retain the independent ordering and
  layout prerequisite; coordinate with
  [juju/juju#23907](https://github.com/juju/juju/pull/23907) and the
  [4.2 raw-placeholder work](../4.2-raw-sql-placeholders/status.md).
  Refresh upstream and audit their final heads before integration.
- The separately owned 4.1 CI and disposable-integration reservations remain
  unchanged. Coordinate their 4.2 continuation with their owner; no new
  branches, implementation or transfer of those reservations is implied.

The existing [integration plan](../4.1-postgresql-tests/integration-plan.md)
and [H3 contract](../4.1-postgresql-tests/h3-plan.md) remain the active
contracts, with historical baselines identified in place. PostgreSQL controller
runtime support and unrelated shared SQL fixes remain outside this branch.
Publication requires separate approval.
