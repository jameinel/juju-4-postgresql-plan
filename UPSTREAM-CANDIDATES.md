# Upstream candidates

This file owns finding details, not priority or assignments. The
[breakout queue](UPSTREAM-PLAN.md#breakout-queue) identifies agreed scopes
and open decisions. Unranked candidates need agreement on scope, behavior
and tests before [reservation](UPSTREAM-PLAN.md#breakout-claims). The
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

Several files move in juju/juju#23907. Check the named objects on the
current base, not just the historical paths or dialect IDs.

### X29 joins without a predicate

In `v_model_all`, use `LEFT JOIN controller AS ctrli ON TRUE`: a missing
controller must leave the model visible with a NULL controller UUID. Use
`CROSS JOIN` for the singleton model in `v_secret_permission` and
`v_secret_owner`, and the singleton agent version in
`v_machine_target_agent_version` and `v_unit_target_agent_version`. Check
cardinality with the singleton absent and present. juju/juju#23695 fixed
the storage detach query (X38), not these views.

### X16 `v_user_last_login`

Remove the bare `time` beside `MAX(time)` in the controller view. Preserve
one latest timestamp per user, including ties across models, and the
`time.Time` scan in `domain/access/state`. Check users with no login, distinct
times and tied latest times. This is separate from the secret queries (U19)
and the cloud certificate grouping fixed by juju/juju#23784.

### Duplicate foreign key name

On `application_remote_consumer`, rename only the `fk_offer_connection_uuid`
that references `application`. Check for name consumers and verify that
`offer_connection_uuid` still references **both** `application` and
`offer_connection`. juju/juju#24161 edits the same file, not this constraint.

### X31 constraint order

`GetApplicationConstraints` promises insertion order. Propose explicit input
positions for `constraint_tag`, `constraint_space` and `constraint_zone` in
all writers and `v_application_constraint`. Preserve order through replacement,
space deletion (gaps) and export/import. The 4.1 payload has no positions:
agree whether to use the order received per constraint on legacy import.
juju/juju#23692 addressed block commands, not these lists.

### X25 `allocate_public_ip`

The domain uses `*bool`, but SQLite `STRICT` rejects `BOOLEAN` and the
export generator sees `INT` as `*int64`. Keep `STRICT`. Agree on the storage
constraint and 4.2 representation together; preserve unset, false and true
through normal reads, writes and import of released integer payloads.
juju/juju#23690 changed `removal.force` in a non-`STRICT` table.

### X8 unquoted `user`

Decided (user, 2026-12-31): one PR to `main` that writes the `user` table as
`"user"` everywhere, including the schema files. Do not split it, and do not
wait for juju/juju#24054. Preserve query results and NULL handling, and don't
change placeholder style in this work.

Inventory at `a6056f4a69`, 77 references in 32 files:

- Production queries: 32 in seven files, in the `access`, `credential`,
  `keymanager`, `model`, `modelmigration` and `ssh` state packages.
- Test SQL: 30 in 18 files, including `domain/model/state/testing/model.go`,
  `agent/agentbootstrap` and `cmd/jujud/agent/recover_replay_test.go`.
- Schema: 15 in seven files under `domain/schema/controller/sql/`.

Notes from a trial of the change (scratch copy, removed):

- SQLair's parser does not accept `"user".uuid AS &Type.field`: it generates
  a second `AS`, which is invalid SQL. Use an alias, `FROM "user" AS u`, in
  queries that qualify output columns. Rename the `v_user_auth AS user` alias
  in `domain/access/state/user.go` too.
- Conflicts: 14 test files with juju/juju#24054 and one file with
  juju/juju#23907. This change edits single lines in each, so whichever lands
  second can keep both sides. There were none with juju/juju#24182.
- In the affected packages, PostgreSQL failures fell from 590 to 207 with the
  Go changes, and `user` caused none of the 207. SQLite passed with the
  production queries changed. Still to run: SQLite with every change, and
  dqlite.
- Quoting the schema files fixes no tests, because `pgschemagen` already
  quotes them. It is for consistency, and lets the generator drop that rule.

### Other schema candidates

| Finding | Scope and next action |
|---|---|
| `BOOLEAN DEFAULT 0` | `flag.value` in `controller/sql/0016-flag.sql`; use `FALSE`. Also audit seed rows that write `0` or `1` to `BOOLEAN` columns. |
| `STRFTIME` defaults (tentative, D56) | Eight `STRFTIME('%Y-%m-%d %H:%M:%f', 'NOW', 'utc')` defaults, including one new on `main` in `controller/sql/0032-openfga.sql`. `CURRENT_TIMESTAMP` is portable and matches the text `DATETIME('now', 'utc')` already writes, but drops milliseconds on SQLite. Decide before proposing. |

## Queries

| Finding | Scope and next action |
|---|---|
| X7 remaining functions | `IFNULL` (4 files), `GROUP_CONCAT`, `INSERT OR IGNORE`, and `DATETIME('now')` in removal, upgrade and change-stream code. Port the non-lease parts of PoC `8930466847` package by package. |
| D16 lease time | Decided: keep database time. Use `CURRENT_TIMESTAMP` for the comparison and compute the expiry from the database time read in the transaction, keeping whole-second text. Do not port the PoC's earlier controller-clock binding. A clock that stays correct across leader changes and clock steps is a separate design. |
| Lease migration `date('now')` | `domain/lease/state/migration.go:51` selects `expiry >= date('now')`, which is midnight UTC, so it also exports leases that expired earlier today. Confirm the intent, then add a test with an expired lease. |
| X5 scalar `MAX` | `SetLastLogTransferTime` in `domain/modelmigration/state/model/state.go`; use `CASE`, as in PoC `1e25d5bf39`. |
| X2 empty `IN` | [Juju caller-level fix](upstream/sqlair-empty-in/status.md), as a separate PR (user, 2026-12-31). Inventory empty `IN` and `NOT IN` inputs and keep each operation's contract. Not a SQLAir change. |
| Pending charm order | `GetLatestPendingCharmhubCharm` takes the first row by `create_time DESC`, but `setCharmState` omits `create_time`, so charms created at the same instant order arbitrarily. Bind the domain clock's time in UTC and add a tiebreak. Independent of the `STRFTIME` decision. |
| X3/X4 other upserts | Sequence allocation landed in juju/juju#23731. Inventory what remains before scoping; keep unrelated conflict paths separate. Includes the ambiguous `disabled` in the `user_authentication` upsert in `domain/access/state/user.go`, which X8 hides and which stops 41 tests once X8 is fixed. |
| X33 stored bytes | A stored-bytes metric such as `pg_column_size` needs backend-aware state code. juju/juju#23693 measures text size and does not provide it. |
| Raw SQL to SQLAir | Translate suitable raw queries, including test helpers, instead of numbering their placeholders. Inventory exceptions and agree scope first. |
| U11 watcher follow-up | Scoping the remote watcher to one offer connection is separate from juju/juju#24161. Agree the event and isolation contract first. |

### X18 ignored constraint errors

Four writes on `main` (checked at `a6056f4a69`) ignore a unique or primary
key error and then commit the transaction: `ensureFutureUnitNetNode`,
`RequireMachineReboot`, `AllowCloudType` and `EnsureExternalUser`. SQLite
undoes only the failed statement, so this is correct on dqlite; PostgreSQL
aborts the transaction. Use `ON CONFLICT DO NOTHING` in the first three. In
`EnsureExternalUser`, look the user up before adding it, as in PoC
`25335e4cb2`, because it shares `AddUser` with callers that need the
"already exists" error. Keep all four idempotent. No schema change.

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
