# 4.2 X16 user last login

[Dashboard](../../UPSTREAM-PLAN.md) |
[Scope](../../UPSTREAM-CANDIDATES.md#x16-v_user_last_login) |
[Validation](../../.github/skills/upstream-breakout/references/validation.md)

## Current state and next actions

- Owner/session: `8d0d15ff-eba9-44ed-9786-0359243b2c68`, transferred by the
  user on 2026-12-30 from `d65bd220-d2c4-44f8-9b84-144fe6df7ee7`.
- Reserved 2026-12-30 with the coordinator's exclusive reservation window.
- Target: `juju/juju:main`, observed at
  `a6056f4a692fe1b51e7559741cb4a49fe32ff2a1` on 2026-12-30.
- Branch: `4.2-x16-user-last-login`.
- Worktree: `.worktrees/4.2-x16-user-last-login` under the primary checkout.
- Base: `a6056f4a692fe1b51e7559741cb4a49fe32ff2a1`.
- Published branch head: `fb5e7a65b794280320b2b5c4463318415c767647`, on top
  of the anti-join commit `e58cfd5cd7ba34ab39bf2778dee71a43317c3fdb`.
- PR: [juju/juju#24182](https://github.com/juju/juju/pull/24182), created
  2026-12-30 with user approval; open, not a draft, against `main`. GitHub
  confirmed the head, and the body matches [pr.md](pr.md).
- Decided by the user on 2026-12-30: the Go state writer enforces UTC, and
  the view uses the correlated subquery.
- Existing local-time rows need no separate repair: the user confirmed that
  moving from 4.0.x to this code requires a migration. The only non-test
  insert is in `UpdateLastModelLogin`, and both the older import and the v8
  import reach it, so migrated values become UTC. This was checked by
  reading the code, not by a live migration.
- Not tested: a live controller, a live migration or the full pre-check.
- Next: watch CI and reviews. After landing, the PoC can drop its
  `0210-model-last-login` override.

## History of the original view and writer, 2026-12-30

- [juju/juju#17332](https://github.com/juju/juju/pull/17332) (merged
  2024-06-03) added the table and view. Its first draft avoided `MAX` with
  `GROUP BY user_uuid ORDER BY time DESC LIMIT 1`.
  [manadart noted](https://github.com/juju/juju/pull/17332#discussion_r1587974059)
  that this limits the whole view to one row, and suggested the bare `time`
  beside a dummy `MAX(time)`. Our `LIMIT` is inside a subquery correlated on
  the user, so it applies per user. No reviewer discussed SQL portability or
  offsets.
- [juju/juju#22949](https://github.com/juju/juju/pull/22949) (merged
  2026-07-27) added the `(user_uuid, time)` index to support real lookups. Its
  description also cautions against broad views in targeted queries.
- The original writer used SQLite's UTC clock.
  [juju/juju#17970](https://github.com/juju/juju/pull/17970) (merged
  2024-08-30) changed it to `time.Now()` without UTC conversion.
  [juju/juju#21773](https://github.com/juju/juju/pull/21773) (merged
  2026-02-18) added `.UTC()` in the service login path only.
- Checked at the tags: v4.0.0, v4.0.1 and v4.0.2 store local time; v4.0.3,
  v4.0.5 and v4.1.0 store UTC. Earlier claims below that normal producers use
  UTC do not hold for those three releases. Rows are non-UTC only if the
  controller's local time zone was not UTC; none has been observed. A row
  stays that way until the user logs in to that model again. Migration into a
  controller with this change normalizes it through `SetLastModelLogin`.

## Correlated view and UTC writer, 2026-12-30

The view selects each user's `time` with a correlated
`ORDER BY time DESC LIMIT 1`. This supersedes the anti-join and the
grouped-maximum join described below. Selecting the column keeps its declared
type, which both drivers need to scan stored text into `time.Time`; `MAX()`
has no declared type. The view now has a NULL row for users with no login;
all three consumers left join it, so their results are unchanged.

`UpdateLastModelLogin` in state converts to UTC, covering both the login and
import paths. Recovery inserts rows directly and still preserves an existing
non-UTC value.

- SQLite and real dqlite (`dqlite,libsqlite3`), both `-race`:
  `./domain/access/...`, `./domain/schema/...`, `./domain/recovery/state`,
  `./domain/export/state/controller` and
  `./domain/modelmigration/state/controller` passed. With the old writer, the
  mixed-offset case failed on SQLite.
- `make rebuild-export` made no changes; scoped golangci-lint, `txncheck` and
  `git diff --check` passed.
- PostgreSQL 16.15, optional evidence requested by the user. The PoC at
  `0361fde892` was built with overlays of the generated view, writer and
  tests; its worktree was not modified. The PostgreSQL schema was generated
  without the PoC's `0210-model-last-login` override.
  - Original view: schema creation fails with SQLSTATE 42803.
  - Grouped-maximum join: `TestUserLastLoginAcrossModels` passed.
  - Correlated view: full `./domain/access/state` passed with `-race`, 95
    tests, including that regression.
  - An unreachable URL made the test fail to connect, which confirms that
    the harness selects PostgreSQL.
- Reconciliation: the PoC can drop its `0210-model-last-login` override
  once it takes this view.

Best observed time for one user / all users, with 1,000 users and 200 models.
These are small local comparisons, not production benchmarks. PostgreSQL used
analyzed temporary tables, and its server settings were not recorded.

| View | SQLite 3.53.3 | dqlite (3.46.1) | PostgreSQL 16.15 |
|---|---|---|---|
| Original | 10.0 / 10.9 ms | 10.9 / 52.5 ms | rejected |
| Anti-join | 41.3 / 42.2 ms | 45.0 / 86.8 ms | 0.44 / 86.9 ms |
| Grouped join | 10.1 / 10.9 ms | 11.1 / 53.0 ms | 0.07 / 20.5 ms |
| Correlated | 0.008 / 1.2 ms | 0.08 / 41.5 ms | 0.02 / 3.1 ms |

SQLite and dqlite materialize the first three views for every user, even for
one-user lookups. All three engines use the `(user_uuid, time)` index for the
correlated view.

## Scope and acceptance

Remove the bare `time` beside `MAX(time)` in controller view
`v_user_last_login` without changing the externally observable results.
Preserve one latest typed timestamp per user, including tied latest times
across models, and retain `time.Time` scanning in `domain/access/state`.
Cover no login, distinct times and ties. Validate SQLite and real dqlite,
and applicable fresh-schema and upgrade paths. No PostgreSQL runtime
dependency or PoC integration is in scope.

The view in main's `domain/schema/controller/sql/0019-model-last-login.sql`
contains the defect. juju/juju#23784 fixes different grouped columns;
juju/juju#24140 changes related state files but not this view. Schema
layout work in juju/juju#23907 may move the file and must be coordinated.

## Superseded implementation and validation, 2026-12-30

The local follow-up groups `MAX(time)` per user and joins back to the original
typed timestamp; `DISTINCT` collapses equal latest times. No ungrouped
projection or aggregate timestamp scan remains. The unused `t` column had no
repository consumers. The table, writer and export formats are unchanged.
`main` is 4.2-beta1, and its base DDL may change because no supported
in-place upgrade depends on the beta's patch hashes. Cross-minor movement
uses export/import, not an in-place controller database upgrade.

- SQLite and real dqlite (`dqlite,libsqlite3`), both with `-race`:
  affected `./domain/access/state` and `./domain/schema` suites passed.
  The new regression covers no login, distinct times, equal latest times,
  all three user readers and timestamp scans. Host pkg-config reports
  dqlite 1.18.8, matching the snap pin.
- SQLite and dqlite with `-race`: `./domain/export/state/controller`,
  `./domain/recovery/state` and `./domain/modelmigration/state/controller`
  suites passed. A new focused recovery test additionally writes login rows,
  exports, decodes and restores them, then checks the user reader on both
  backends.
- SQLite `go test -race -count=1 -timeout 120s
  ./domain/access/modelmigration ./domain/access/service` passed; these
  suites include mocked last-login import coverage, not a live migration.
- `make rebuild-export` passed without generated changes; scoped
  golangci-lint for access/state, schema and recovery/state, `txncheck`,
  `gci` and `git diff --check` passed.
- The cumulative controller upgrade test skips when there are no 4.2
  post-patches. A live 4.1-to-4.2 migration, full pre-check, PostgreSQL
  execution and a live controller exercise were not run.
- The standalone SQLite QA commands in the PR draft were run successfully.
  The coordinator subsequently requested test-case references in the PR
  instead of that isolated SQLite exercise.
- A diagnostic using the actual writer observed `time.Time` from the direct
  column and a string from `MAX(time)` on both SQLite and dqlite; direct and
  SQLair scans of the aggregate into `time.Time` failed on both. The temporary
  diagnostic was removed.
- After replacing `NOT EXISTS` with the grouped-maximum join, the full access
  state, schema and recovery state suites passed on both backends with
  `-race`; `make rebuild-export` again produced no generated changes.

## Resolved investigation: timestamp ordering and plans, 2026-12-30

The actual state writer stores SQLite `TIMESTAMP` values as text on both
SQLite and real dqlite. A diagnostic inserted `2026-01-01 12:00:00+02:00`
(10:00 UTC) and `2026-01-01 11:00:00+00:00` (11:00 UTC) for one user.
Both backends returned the former as `MAX(time)` and as the user's latest
login. The pushed anti-join compares the same values and has the same
ordering problem; the original bare-aggregate query also used `MAX(time)`.
This is a demonstrated input to the state writer, not evidence that a
production controller has such rows. Ordinary service login updates use
UTC. The state writer truncates without UTC normalization, and
`SetLastModelLogin` passes its input through.

On both backends `CAST(MAX(time) AS TIMESTAMP)` yielded integer `2026` for
the sample, not a timestamp. Converting the returned string does not fix
ordering that already happened in SQL. Diagnostic tests were temporary and
removed.

Both backends' `EXPLAIN QUERY PLAN` output used the existing covering index
`idx_model_last_login_user_uuid_time` (`user_uuid`, `time`). For a user
lookup through the view's left join, both the original and the revised view
materialized and scanned all login entries. The grouped-maximum join added
index lookups and a temporary B-tree for `DISTINCT`; the anti-join used
indexed correlated lookups. Plans are not benchmarks and the observations
used a small fixture.

### Producer and import investigation

- On main at `a6056f4a69` and the checked 4.0/4.1 refs
  (`c5db6f5597` / `ef513572b1`), normal service login updates explicitly use
  `clock.Now().UTC()`; the state writer truncates to seconds. Both tested
  drivers stored a UTC value as `2026-01-01 11:00:00+00:00`.
- The checked 3.6 ref `edd1441dc2` exports last connections with `.UTC()`
  in `state/migration_export.go:2186`. A serialized legacy-description
  import diagnostic supplied `12:00+02:00`; after serialization and
  deserialization it was `10:00 UTC` and both supported backends stored the
  UTC representation. This is one tested payload, not a proof of every
  accepted legacy representation.
- The new controller-model migration path reads the source database's typed
  timestamp and carries it through its envelope and `SetLastModelLogin`
  without explicit UTC conversion. Ordinary UTC source data therefore stays
  UTC. A modified `TestImportModelHappyPath` supplied a non-UTC controller
  model timestamp directly to the importer: both backends stored the
  `+02:00` representation, even though its per-model reader returned the
  equivalent UTC instant. The diagnostic did not exercise the RPC wire or
  establish that a normal source controller would produce such a value.
- A recovery diagnostic seeded a non-UTC value using the state writer, then
  exported and restored the controller dump. Both backends preserved its
  offset. This shows recovery would preserve such existing data, not that
  supported deployments have it.

For uniformly formatted, same-offset timestamps, lexical order matches
chronological order. UTC alone is not enough if textual formats differ.
The normal writer's UTC and whole-second behavior support the coordinator's
hypothesis, but neither the schema nor every input boundary enforces or
documents a uniform representation. Production data was not inspected.
All diagnostic tests were removed. Decide whether this is an established
contract for the breakout and how to handle nonconforming legacy data
before further implementation.

The first focused SQLite run failed because model fixtures created additional
users; the test was corrected to count only the relevant users and then
passed on both backends.
