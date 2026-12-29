# Upstream candidates

Findings that may become upstream work. They are not assignments: each needs
an agreed scope, behavior contract and tests before it can be reserved in
[UPSTREAM-PLAN.md](UPSTREAM-PLAN.md#breakout-claims). The
[acceptance contract](UPSTREAM-PLAN.md#purpose-and-sqlschema-acceptance)
applies to every SQL and schema item.

Everything here targets `main` unless the user decides otherwise. Constructs
were checked against `main` at `a6056f4a69` on 2026-12-29 and are still
present, except where a row says it was not checked. Finding IDs (`U`, `X`)
are defined in [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md) and
[DIALECT.md](DIALECT.md).

## Schema

Each of these is hidden in the PoC by a Stage 4 override, a generator rewrite
or a PoC-only commit. Removing that override after the shared fix lands is
the PoC integration owner's work, not part of the upstream change.

Several of these files also move in juju/juju#23907. Agree the order before
starting.

| Finding | Scope and next action |
|---|---|
| X29 joins without a predicate | Five views: `v_model_all`, `v_secret_permission`, `v_secret_owner`, `v_machine_target_agent_version`, `v_unit_target_agent_version`. Use explicit `CROSS JOIN`, as juju/juju#23695 did for X38. |
| X16 `v_user_last_login` | Remove the bare column in `controller/sql/0019-model-last-login.sql`. The result must still scan as `time.Time` on dqlite. Verify the last-login read paths on SQLite and dqlite. |
| Duplicate foreign key name | Rename one `fk_offer_connection_uuid` on `application_remote_consumer` in `model/sql/0034-cross-model-relation.sql`. Check that nothing refers to the name. |
| X31 constraint order | `v_application_constraint` orders by implicit `rowid`, and `GetApplicationConstraints` documents insertion order. Add a sequence column to `constraint_tag`, `constraint_space` and `constraint_zone`, written from the input slice index, and order the view by it. Every writer deletes and reinserts the whole list; `network/state/space_remove.go` deletes single rows, which only leaves gaps. Check that export and import keep the order. Removes D17's PostgreSQL-only identity columns. |
| X8 unquoted `user` | Quote `user` in state code, tests and schema DDL. Valid SQLite; removes the generator's quoting. Includes the fixture from juju/juju#23765. |
| `BOOLEAN DEFAULT 0` | `flag.value` in `controller/sql/0016-flag.sql`; use `FALSE`. Also audit seed rows that write `0` or `1` to `BOOLEAN` columns. |
| `STRFTIME` defaults (tentative, D56) | Eight `STRFTIME('%Y-%m-%d %H:%M:%f', 'NOW', 'utc')` defaults, including one new on `main` in `controller/sql/0032-openfga.sql`. `CURRENT_TIMESTAMP` is portable and matches the text `DATETIME('now', 'utc')` already writes, but drops milliseconds on SQLite. Decide before proposing. |
| X25 `allocate_public_ip` | `INT` in a `STRICT` table. SQLite rejects `BOOLEAN` there, so a direct type change is not possible, and the user prefers to keep the existing `STRICT` tables. The export format decision was deferred; the PoC override stays. Resolve schema, export and import together. |

## Queries

| Finding | Scope and next action |
|---|---|
| X7 remaining functions | `IFNULL` (4 files), `GROUP_CONCAT`, `INSERT OR IGNORE`, and `DATETIME('now')` in removal, upgrade and change-stream code. Port the non-lease parts of PoC `8930466847` package by package. |
| D16 lease time | Decided: keep database time. Use `CURRENT_TIMESTAMP` for the comparison and compute the expiry from the database time read in the transaction, keeping whole-second text. Do not port the PoC's earlier controller-clock binding. A clock that stays correct across leader changes and clock steps is a separate design. |
| Lease migration `date('now')` | `domain/lease/state/migration.go:51` selects `expiry >= date('now')`, which is midnight UTC, so it also exports leases that expired earlier today. Confirm the intent, then add a test with an expired lease. |
| X5 scalar `MAX` | `SetLastLogTransferTime` in `domain/modelmigration/state/model/state.go`; use `CASE`, as in PoC `1e25d5bf39`. |
| X2 empty `IN` | [Juju caller-level fix](upstream/sqlair-empty-in/status.md), planned as H3.1 of the PostgreSQL test work. Inventory empty `IN` and `NOT IN` inputs and keep each operation's contract. Not a SQLAir change. |
| Pending charm order | `GetLatestPendingCharmhubCharm` takes the first row by `create_time DESC`, but `setCharmState` omits `create_time`, so charms created at the same instant order arbitrarily. Bind the domain clock's time in UTC and add a tiebreak. Independent of the `STRFTIME` decision. |
| X18 ignored constraint errors | Four writes on `main` (checked at `a6056f4a69`) ignore a unique or primary key error and then commit the transaction: `RequireMachineReboot`, `EnsureExternalUser`, `AllowCloudType` and the future unit's net node insert. SQLite undoes only the failed statement, so this is correct on dqlite; PostgreSQL aborts the transaction. Use `ON CONFLICT DO NOTHING`, as in PoC `25335e4cb2`. |
| X3/X4 other upserts | Sequence allocation landed in juju/juju#23731. Inventory what remains before scoping; keep unrelated conflict paths separate. |
| X33 stored bytes | A stored-bytes metric such as `pg_column_size` needs backend-aware state code. juju/juju#23693 measures text size and does not provide it. |
| Raw SQL to SQLAir | Translate suitable raw queries, including test helpers, instead of numbering their placeholders. Inventory exceptions and agree scope first. |
| U11 watcher follow-up | Scoping the remote watcher to one offer connection is separate from juju/juju#24161. Agree the event and isolation contract first. |

## Runtime and tests

### dqlite rollback during checkpoint (2026-12-19)

The gateway can reject `ROLLBACK` while the checkpoint lock is held, leaving
the SQLite write transaction open. A controlled Go reproduction showed
`database/sql` reusing that connection with its transaction still active.
The behavior predates the follower-apply change and does not block it. No
link to the reported Juju SIGSEGV has been established.

[canonical/dqlite#941](https://github.com/canonical/dqlite/issues/941) has C
tests for current behavior and an example of the desired contract; the
[local issue text](upstream/dqlite-follower-apply/issue-checkpoint-rollback.md)
is retained. Decide the rollback and connection-lifetime contract across
dqlite and its clients before implementing a fix.

### Charm downloads stall on an existing HA controller (2026-12-14)

During the
[paired 4x4 benchmark setup](investigations/dqlite-ha-write-performance.md#paired-benchmark-script-validation-2026-12-14-utc)
on stock `4.1` at `463510a07e`, all 16 machines started on an existing
three-voter controller, but units stayed at `agent initialising` with logs
stopped at `downloading ... from API server`. Earlier models had used the same
charm revisions; that does not prove the new models' charm objects were on
every voter. Nothing ties the stall to ZFS.

Start with one new model and one charm revision on a controller already in
HA. Compare one install with concurrent installs of the same revision.
Identify the serving API node, check object availability on each voter, and
trace the in-flight fetch and its waiters. Stop at a minimal reproducer and a
defined completion or error contract before proposing a fix.

### Machine SSH handler test race

CI for juju/juju#23805 reported a data race in
`internal/worker/sshserver/handlers/machine` (2026-11-13): an SFTP handler was
still logging while its test finished. `startSSHTestServer` closes its
listener during cleanup but does not wait for handler goroutines; `main` at
`a6056f4a69` still does this. Repeated local race runs passed. Make cleanup
wait for the handlers instead of suppressing the report.
[Original note](history/juju-4.1-followups.md#fix-the-machine-ssh-handler-test-teardown-race).

### dqlite 1.18.8 workarounds

`main` and 4.1 use dqlite 1.18.8, which includes the merges of
canonical/dqlite#883, #918 and #920. A dependency version alone does not
justify removing a workaround. What remains:

- **`RETURNING` and errors:** owned by
  [`dqlite-returning-errors`](upstream/dqlite-returning-errors/status.md),
  which is blocked on SQLair losing a SQLite iteration error. Test
  canonical/dqlite#920's busy path separately.
- **Export NULL markers:** the controller export still selects explicit
  `*_is_null` columns. Prove uncast NULL Boolean and timestamp results on
  SQLite and real dqlite, then remove markers individually, keeping the backup
  format. The logging and machine casts are already gone (juju/juju#23759).
- **Provenance:** record the version of the library actually linked, not the
  one requested. On `main` that is the host's `libdqlite` package. On 4.1 it
  is the shared `_deps`, which can keep an older library because
  `dqlite-install-if-missing` only checks that a directory exists.

The [archived plan](history/upstream-plan-2026-12-29.md#dqlite-1188-verification-and-cleanup-plan-2026-11-30)
has the full checklist and the November probe results.

## Closed since the last review

| Candidate | Outcome |
|---|---|
| Relation-settings hash collisions | Fixed by juju/juju#24012, merged 2026-12-03. Both hash writers now encode settings as JSON, with a key-boundary test. |
| Empty cross-model application databags | Fixed by juju/juju#24014, merged 2026-12-08. The field uses `omitzero`, and only a nil map means "no update". Older-peer behavior was not checked here. |
| X7 `IIF` | juju/juju#23751 landed and is in `main`; no `IIF` remains in `domain/`. |
| X24 membership shorthand | juju/juju#23750 landed. |
| Egress watcher test timeout | juju/juju#23956 landed 2026-11-27 and is in 4.1 and `main`. It deletes both networks in one transaction, as our note suggested. |
| Controller presence test flake | juju/juju#23885 landed. |
| Schema definition order | Carried by juju/juju#23907. |
