# Upstream fix register

Concrete fixes and shared portability improvements exposed by the PoC.
Their release value does not depend on finishing PostgreSQL support or HA.
Classes are defined in [PLAN.md](PLAN.md#session-protocol). "Fixed" in the
Status column means implemented in the PoC, not reviewed or merged upstream.

This register maps findings to PoC commits and upstream branches. It does not
track review or CI. Branch records own that,
[UPSTREAM-PLAN.md](UPSTREAM-PLAN.md) lists what is open,
[UPSTREAM-CANDIDATES.md](UPSTREAM-CANDIDATES.md) lists findings with no task
yet, and [UPSTREAM-DONE.md](UPSTREAM-DONE.md) summarizes completed work.

The version before the 4.2 move, with the November and December
reconciliation records, repair findings and source commits, is in
[history/upstream-fixes-2026-12-29.md](history/upstream-fixes-2026-12-29.md).

Upstream fixes follow the
[SQL/schema acceptance contract](UPSTREAM-PLAN.md#purpose-and-sqlschema-acceptance)
(D55): correct the shared SQL/schema root cause, not merely its Go binding or
scanning boundary. The final patch remains SQLite/dqlite-only. A PoC source
commit's approach is not a required design.

## Keeping the register current

Workers record new findings and evidence in their assigned record and notify
the coordinator, including when no implementation task exists yet. The
coordinator updates this register at handoff, landing or a requested sweep.
Distinguish found, implemented, reviewed, landed and reintegrated.

When a finding is ready to assign, create a self-contained `status.md` with
the problem and required behavior, then reserve and link it in
UPSTREAM-PLAN.md. Do not require this register or PoC setup for upstream QA.

## Extraction gate

For each proposed upstream change:

- Identify the dqlite defect or portability benefit and any behaviour delta.
  Explain why the actual SQL and stored types resolve it; successful Go
  conversions or passing permissive-backend tests alone are insufficient.
  If the proposed extraction preserves an incorrect schema or contradicts
  the task's constraints, ask the user before implementing.
- Isolate a coherent patch with no PostgreSQL-only or generated dependencies.
  Verify the extracted patch; do not assume PoC commits are self-contained.
- Carry focused behavior coverage and SQLite plus real-dqlite evidence on
  the target revision. Preserve compatibility with legacy import/export
  payloads through validated boundary conversions where needed; current
  generated types should reflect the corrected schema, not freeze the old
  representation. Check recovery and the release's schema-evolution policy.
  PostgreSQL execution is optional for uncertain semantics and must be
  reported separately; it replaces neither supported backend's checks.
- Record the PoC commit, extraction adjustments, validation and upstream
  disposition (not proposed / in review / merged / deferred).

## Findings

PoC commits in the Status column are as recorded at the time; many have been
restacked since. The
[4.2 reconciliation](#onto-main-at-a6056f4a692f-2026-12-29) uses the commits
in the new stack.

| ID | Class | Location | Defect on dqlite | Status |
|---|---|---|---|---|
| U1 | bug | `v_revision_updater_application_unit` (model schema) | Grouped by `u.uuid`, so it returned one row per unit instead of one unit count per application (D18). | Fixed on PoC Stage 4 (D18). Branch records: [4.1-sqlite-integers](upstream/4.1-sqlite-integers/status.md). |
| U2 | latent | Model and controller schema, eleven lookup FK columns | Declared `TEXT` while referencing integer lookup IDs. SQLite coercion hid the mismatch, and exports carried the IDs as strings. | Fixed on PoC Stage 4 with U1. Branch records: [4.1-sqlite-integers](upstream/4.1-sqlite-integers/status.md). |
| U3 | latent | `internal/database/bootstrap.go` `InsertControllerNodeID` | Bound a `uint64` to the `TEXT` `dqlite_node_id` column. It worked only because the bootstrap node always uses go-dqlite's `BootstrapID` (high bit clear); `database/sql` rejects a `uint64` with the high bit set. | Fixed on PoC Stage 6; preserve full unsigned node IDs as text. Branch records: [4.1-controller-node-id-text](upstream/4.1-controller-node-id-text/status.md). |
| U4 | latent (test) | `domain/lease/state/migration_test.go` | Seeded leases with `date('now')` and discarded the `StdTxn` error, so a failed seed went unnoticed and the tests checked an empty table. | PoC Stage 6 binds timestamps; the merged upstream fix retained SQLite fixture expressions. Branch records: [4.1-lease-migration-tests](upstream/4.1-lease-migration-tests/status.md); [lease-migration-fixture-timestamps](upstream/lease-migration-fixture-timestamps/status.md). |
| U5 | latent (test) | `domain/changestream/state/state_test.go` `insertControllerNodes`; `domain/upgrade/state/state_test.go` | Insert integer `dqlite_node_id` values into the `TEXT` column, relying on SQLite type affinity. | Stage 6 fixture fixes landed upstream; PoC duplicate dropped 2026-11-05. Branch records: [4.1-controller-node-id-text](upstream/4.1-controller-node-id-text/status.md). |
| U6 | latent (test) | `domain/model/state/testing/model.go` (lines 122, 240) | Uses `""` as an empty string literal. SQLite accepts double-quoted strings only as a legacy misfeature; standard SQL reads `""` as an identifier. | Fixed on PoC Stage 6 (49 files). Branch records: [4.1-sql-test-literals](upstream/4.1-sql-test-literals/status.md). |
| U7 | bug | `v_model_config` (model patch 0027) read by `domain/modelconfig/state` `ModelConfig` | If `model_config` also holds `agent-stream`, the view returns two `agent-stream` rows and `ModelConfig` keeps the last. SQLite's `UNION` sorts, so the `agent_version` stream wins only when it sorts after the config value (DIALECT.md X15). | Fixed on PoC Stage 6; [#23683](https://github.com/juju/juju/pull/23683) merged upstream on 2026-11-19 as `59dcd6d951814fa098a11ca3be103314bb6894e8`. Compared statically 2026-12-29 at `09=8458846083`: both PoC dialects carry the landed view, and the residual PoC commit `7d742a3669` only adds a test. Branch record: [4.1-model-config-precedence](upstream/4.1-model-config-precedence/status.md). |
| U8 | latent | Controller schema: `user_activation_key.activation_key`, the eight `bakery_config` key columns, `macaroon_root_key.root_key` | Declared `TEXT` but bound as raw random bytes (activation key, bakery key pairs, `dbrootkeystore` root keys). SQLite stores them as BLOBs regardless; `domain/schema/storage.go` `binaryTextColumns` and recovery carried the mismatch, and exports typed them as strings. PostgreSQL rejects them (DIALECT.md X11), breaking `add-user`, the bootstrap worker's bakery initialisation and macaroon minting. | Fixed on PoC Stage 6; PostgreSQL generated paths are not part of upstream extraction. Branch records: [4.1-binary-key-columns](upstream/4.1-binary-key-columns/status.md). |
| U9 | latent | Model schema `removal.force` | Declared `INT` while every writer binds a Go bool or `FALSE` and every reader scans a bool. SQLite stores booleans as integers, so the mismatch was hidden, and exports carried the flag as an integer. PostgreSQL rejects a boolean for `bigint` (DIALECT.md X25). | Fixed on PoC Stage 6; retain legacy 0/1 import conversion. Branch records: [4.1-removal-force-boolean](upstream/4.1-removal-force-boolean/status.md). |
| U10 | portability | `domain/blockcommand/state` `GetBlocks` | Ordered by `rowid`, an implicit SQLite column that PostgreSQL lacks (DIALECT.md X31). On dqlite the order was insertion order. | Fixed on PoC Stage 5 (D31); intentional type-order behavior. Branch records: [4.1-blockcommand-order](upstream/4.1-blockcommand-order/status.md). |
| U11 | latent | `domain/crossmodelrelation/state/model/secrets.go` (two queries) | Group by `sruc.secret_id` but select `sr.uuid` and test `sruc.current_revision` in `HAVING`, so with several consuming units SQLite picks an arbitrary unit row (DIALECT.md X16). Also uses `instr` (X30). | Local fix reconciled 2026-11-05. The remote fix is now [juju/juju#24161](https://github.com/juju/juju/pull/24161) on `main`, open; compare the D43 cherry-pick after it lands. Branch records: [4.1-crossmodel-secret-revisions](upstream/4.1-crossmodel-secret-revisions/status.md); [4.1-local-secret-revisions](upstream/4.1-local-secret-revisions/status.md). |
| U12 | latent | Model schema `relation_status_type.id`, `relation_status.relation_status_type_id` | Declared `TEXT` while the seed rows, `EncodeRelationStatus` and every writer use integers and the offer view compares with `1`. SQLite coercion hid it, and exports carried the ids as strings. pgx will not encode a Go int for `TEXT` (DIALECT.md X23). | Fixed on PoC Stage 6 (D30), with legacy text-ID import conversion. Branch records: [4.1-sqlite-integers](upstream/4.1-sqlite-integers/status.md). |
| U13 | bug | `domain/keymanager/state` `ensureUserPublicKey` | Read the new key id with `LastInsertId`. When the `INSERT ... SELECT` inserted nothing because the fingerprint hash algorithm was unknown, SQLite returned the connection's previous rowid, so the model could be linked to an unrelated key. | Fixed on PoC Stage 5 (D36); merged keymanager follow-up is included in the 2026-11-11 rebase. Branch records: [4.1-keymanager-insert-id](upstream/4.1-keymanager-insert-id/status.md); [4.1-lxd-default-bases](upstream/4.1-lxd-default-bases/status.md). |
| U14 | bug | `internal/worker/dbaccessor/tracker.go` | Leaked database pools. `openDatabase` did not close the pool when setting the foreign keys pragma failed; `newTrackedDBWorker` did not close it when model initialisation failed; `ensureDBAliveAndOpenIfRequired` never closed replacement pools it opened during reopen attempts that then failed their ping. Each leak kept a pool open until the process exited. | Stage 8 `b6a7690d80`; reconciled 2026-11-05 with PostgreSQL residual adaptations. Branch records: [4.1-dbaccessor-pool-cleanup](upstream/4.1-dbaccessor-pool-cleanup/status.md). |
| U15 | latent | Model schema tables with a nullable primary key column: `application_exposed_endpoint_cidr` and `_space` (`application_endpoint_uuid`, NULL is the wildcard endpoint), `charm_container_mount.charm_container_key`, `charm_manifest_base` (`os_id`, `track`, `branch`, `architecture_id`). | SQLite allows NULL in a non-integer primary key and treats NULLs as distinct, so wildcard rows insert, but the key does not stop duplicates of them. PostgreSQL makes every primary key column NOT NULL (DIALECT.md X44). **Found in Stage 9 (2026-10-28):** the first PostgreSQL bootstrap failed in `upsertExposedCIDRs` (`domain/application/state/exposed.go`) exposing the controller application with 23502. Only the exposure tables store NULL. | Charm [#23710](https://github.com/juju/juju/pull/23710) merged 2026-11-27; compared statically 2026-12-29, and the PoC carries the landed charm tables with no competing copy. Exposure [#23723](https://github.com/juju/juju/pull/23723) is open against `main`; compare its D43 cherry-pick after it lands. Branch records: [charm](upstream/4.1-nullable-primary-keys/status.md); [exposure](upstream/4.1-application-exposure-scope/status.md). |
| U16 | latent | `domain/agentbinary/state/{controller,model}/state.go` `RegisterAgentBinary` | On a primary key conflict it runs a follow-up `SELECT` in the same transaction. SQLite keeps the transaction usable after the failed statement; PostgreSQL does not (DIALECT.md X18, 25P02 "current transaction is aborted"). The caller's `AlreadyExists` / `AgentBinaryImmutable` handling is never reached. **Found in Stage 9 (2026-10-28):** retries after the U15 failure re-register the binary and fail with 25P02. | D43 cherry-picks replaced by merged shared registration state in the 2026-11-11 rebase. Branch records: [4.1-agentbinary-conflict](upstream/4.1-agentbinary-conflict/status.md). |
| U17 | latent | 48 model and 17 controller single-column `id INT PRIMARY KEY` tables at `8369e6e2a9` | SQLite permits NULL keys; exported `*int64` IDs allow malformed payload rows to reach persistence. | Independent upstream implementation; no PoC integration is recorded. Branch records: [4.1-lookup-key-not-null](upstream/4.1-lookup-key-not-null/status.md). |
| U18 | tooling | `Makefile` `install-dependencies`; static-analysis prerequisites | `install-dependencies` covers Go snap and `libsqlite3-dev`, but not `shellcheck`, `gci`, `golangci-lint` or `stress`. Without `shellcheck`, `STATIC_ANALYSIS=1 make pre-check` stops at dependency checks; without SQLite headers it fails schema generation with `sqlite3.h` missing. The run also reports skipped `go-licenses`, `shfmt` and `govulncheck` checks when those tools are absent. | Open against 4.1 in [#23838](https://github.com/juju/juju/pull/23838), with conflicts, awaiting a [target decision](MIGRATION-4.2.md#5-review-what-still-targets-41), re-review and fresh-install QA. Branch record: [4.1-install-dependencies](upstream/4.1-install-dependencies/status.md). |
| U19 | latent | `domain/secret/state/state.go` (`updateSecret`, `GetRotationExpiryInfo`, `fetchSecrets`, `listCharmSecrets`, `getSecretsRevisionExpiryChanges`); `domain/unitstate/state/commithook.go` `updateCharmSecret` | Bare columns beside `MAX(revision)` (DIALECT.md X16). They rely on SQLite's single-`MAX` rule to read the latest revision's row; with other aggregates or several join rows, the bare columns (policy, expiry, owner) may come from any row. The revision listing also had no `ORDER BY` (X17). **Found in Stage 9 run 3 (2026-11-05):** the controller unit's uniter failed with 42803. | Stage 5 `5e70fcbc84`, `0ed13ff885`, `3a8f0090c2`. Branch records: [4.1-secret-latest-revision](upstream/4.1-secret-latest-revision/status.md). |
| U20 | portability | `domain/network/state` `GetMachineAppBindings` (`subordinate = 0`), `GetUnitAPIAddresses` (`is_caas = 1`); `domain/agentpassword/state/modelstate.go` `MatchesMachinePasswordHashWithNonce` (bare `mci.instance_id` beside `COUNT`) | Correct on dqlite: booleans are integers, and a machine has at most one cloud instance row. PostgreSQL rejects both (X12/42883, X16/42803). **Found 2026-11-05:** network by package validation before bootstrap run 2 (controller API address path); agentpassword by run 2, where every machine agent login failed. | Stage 5 `30e2bca25a`, `ada2a852ee`; Stage 6 test SQL `fa75871904`. Branch records: [4.1-boolean-and-aggregate-literals](upstream/4.1-boolean-and-aggregate-literals/status.md). |
| U21 | latent | `domain/unitstate/state/state.go` `setUnitStateRelation`; `types.go` `unitRelationStateKeyVal` | Binds Go `int` relation IDs into `unit_state_relation.key`, declared `TEXT`. SQLite stores them by affinity, so the schema and Go type disagree unnoticed (DIALECT.md X23). pgx refuses to encode `int` as text, so every uniter relation-state commit fails on PostgreSQL. **Found 2026-11-05** in the `domain/unitstate/state` re-run once U19 no longer masked it. | Integer-schema correction [#23769](https://github.com/juju/juju/pull/23769) merged 2026-11-30 and is in `main`. The text-binding workaround `1afd3b9434` is no longer in the stack. Compared statically 2026-12-29: the key is an integer in both PoC dialects. [Branch record](upstream/4.1-unitstate-relation-key/status.md). |
| U22 | latent | `domain/secretbackend/state/state.go` (`ListSecretBackends`, `ListSecretBackendsForModel`, `getK8sSecretBackendForModel`); `domain/removal/state/controller/secret.go` `getK8sSecretBackendForModel`; `domain/storage/state/instance.go` `GetStorageInstanceInfo` | Bare columns with `GROUP BY` (DIALECT.md X16); storage can return an arbitrary mount point when the schema-permitted duplicate attachments share a filesystem and node. **Found 2026-11-05** by PostgreSQL sweep 2 (secretbackend, 13 failures) and by reading. | Stage 5 `52a0eea6ee`, `367f754dd6`, `640d3bcabf`; certificate-preserving [#23784](https://github.com/juju/juju/pull/23784) merged 2026-12-11. The 4.2 PoC uses `main`'s version, which keeps every CA certificate. Storage [#23766](https://github.com/juju/juju/pull/23766) is open against `main` and on hold. Branch records: [grouped columns](upstream/4.1-x16-grouped-columns/status.md); [storage](upstream/4.1-storage-filesystem-attachment-row/status.md). |
| U23 | portability (PoC bug) | `domain/lease/state/state.go` claim/extend; `internal/worker/leaseexpiry/store.go` | Stock dqlite evaluates `datetime('now', ...)` on the database leader. PoC `8930466847` instead used each controller's clock, allowing skew to expire leases too early or too late; this regression is not a stock-upstream bug. | Fixed in PoC Stage 5 `76aac853dd`: claims and extensions sample database time per transaction attempt, and expiry compares against `CURRENT_TIMESTAMP`. Full affected packages pass on SQLite, real dqlite and PostgreSQL at `09=a3818782aa`. A portable shared SQL change remains an upstream candidate, not proposed; the PoC's PostgreSQL-specific scanner is not an upstream requirement. |
| U24 | latent | `domain/ssh/state/model/state.go` `EnsureMachineVirtualHostKeyByMachineName` and `EnsureUnitVirtualHostKeyByUnitName` | An expected primary-key conflict is followed by a read in the same transaction. SQLite permits this; PostgreSQL aborts the transaction and the read fails with 25P02 (X18). Existing-key and concurrent-creator handling must retain the first persisted host key, not replace it. | Stage 5 `2f55c00439`. [juju/juju#23807](https://github.com/juju/juju/pull/23807) merged 2026-12-18; the 4.2 PoC uses it. Branch records: [4.1-ssh-host-key-conflict](upstream/4.1-ssh-host-key-conflict/status.md). |
| U25 | portability | `domain/controllerupgrader/state/{controller,model}.go` `GetAllAgentStoreBinariesForStream` | The queries project an untyped input stream parameter into every result row; pgx resolves it as text and rejects the Go integer (X9). SQLite accepts it. The field is the same caller-supplied value for every row, not stored data. | Stage 5 `274e1a2e02`. [juju/juju#23806](https://github.com/juju/juju/pull/23806) merged 2026-12-18; the 4.2 PoC uses it. Branch records: [4.1-controllerupgrader-stream-result](upstream/4.1-controllerupgrader-stream-result/status.md). |

### X2: empty-collection membership (PostgreSQL enablement)

SQLite accepts empty `IN ()` / `NOT IN ()`; PostgreSQL rejects them.
The PoC masks this with a Stage 3 driver rewrite. The 2026-11-14 decision
assigns the fix to Juju callers, not sqlair's generic slice expansion:
inventory empty-input contracts and use appropriate guards/query variants.
This is not evidence of incorrect dqlite results.

The [task record](upstream/sqlair-empty-in/status.md) has no caller changes
or validation yet. H3.1 is a checkpoint before affected H4 acceptance,
defaulting to a separate commit in PostgreSQL test enablement, not an
independent robustness PR. Extract a standalone correctness fix only if
the audit finds wrong behavior on existing backends; a large portability
change may warrant a prerequisite PR for reviewability.
After landing, reconcile the caller changes and remove the PoC rewrite;
a sqlair placeholder release alone does not remove this workaround.

### Carried in the PoC with no upstream task

- **Wrapped cancellation in the change stream** (`6a13139d49`): PostgreSQL
  retry handling wraps the cancellation, and `errors.Cause` discards the part
  that identifies it. The user chose on 2026-11-10 to keep this in the PoC and
  propose it with upstream PostgreSQL test support. No SQLite or dqlite
  shutdown defect has been demonstrated.
- **`constraint.allocate_public_ip`** stays `INT` in dqlite, and an override
  makes it `BOOLEAN` on PostgreSQL (DIALECT.md X25). Export types come from
  the dqlite schema, so exporting a PostgreSQL model would not match until
  export generation knows about overrides.
- **Lease timing** (U23), **pending charm order** and **ignored constraint
  errors**: see [candidates](UPSTREAM-CANDIDATES.md#queries).

### Test changes with no upstream home

PoC test commits from the November repair work record where they belong in an
`Upstream-Home` trailer. `new` means unassigned, a branch name or PR means a
follow-up to it, and `none` means PoC-only. At `90f89f0c7c`, 43 commits are
`new`. In the code repository:

```bash
git log --no-show-signature --oneline --grep='^Upstream-Home: new' \
  a6056f4a692f..pg-poc-4.2/09-bootstrap
```

Other test commits have no trailer. These are the ones identified as upstream
candidates:

| PoC commit | Adaptation |
|---|---|
| `757d8583a2` | Compare activated model UUIDs without assuming order (X17). |
| `3a3dbab7ab` | Sequence allocation (juju/juju#23731): keep the WAL pragma on SQLite, replace `RAISE(IGNORE)` triggers, and use one namespace so the write conflict is real on every backend. |
| `57f8875faa` | Controller export (juju/juju#23765): quote the reserved name `user` (X8). |
| `0323a120d7` | Controller constraint messages, a Boolean bound to an integer origin ID, and double-quoted strings in the removal watcher. |

Carry these into the independent harness's
[shared-suite enablement](upstream/4.1-postgresql-tests/integration-plan.md)
(H4), or propose them separately. None is an established runtime defect. The
regression test carried by juju/juju#24054 tests SQLite's first-appearance binding
on purpose; keep both expectations when H4 adopts numbered placeholders.

### Reviewed and not a dqlite defect

Recorded so they are not examined again:

- `PinLease` ignored a unique violation inside its transaction. SQLite undoes
  only the failed statement. Fixed as portability in juju/juju#23729.
- `TestSetAPIAddressesSharedPeerRollsBack` violates a `NOT NULL` on purpose to
  force a rollback. The service never builds that projection.
- Unqualified columns in `ON CONFLICT ... DO UPDATE`, and `ON CONFLICT` with no
  target, are ambiguous or invalid only on PostgreSQL (X3, X4).
- The provisioner scans nullable `sva.read_only` into a bool. SQLair maps NULL
  to false, which matches the storage provisioning path.
- Resource lists link by resource name, not index. Tests compare membership,
  multiplicity and ownership instead of order.
- `domain.StateBase` masks driver error types on purpose, so tests of
  state-returned errors match constraint messages instead.

## PoC reconciliation

| PoC base | Date | Record |
|---|---|---|
| `main` at `a6056f4a692f` | 2026-12-29 | [below](#onto-main-at-a6056f4a692f-2026-12-29); pushed as `pg-poc-4.2/*` |
| `fe1be69516` | 2026-12-04 | [rebuild](history/poc-plan-2026-12-29.md#local-41-rebuild-2026-12-04) |
| `d380e5e4fb` | 2026-11-18 | [record](history/upstream-fixes-2026-12-29.md#poc-reconciliation-onto-d380e5e4fb-2026-11-18) |
| `bd970f693c` | 2026-11-11 | [record](history/upstream-fixes-2026-12-29.md#poc-reconciliation-onto-bd970f693c-2026-11-11) |
| `5259edff43` | 2026-11-05 | [record](history/upstream-fixes-2026-12-29.md#poc-reconciliation-onto-5259edff43-2026-11-05) |

### Onto `main` at `a6056f4a692f` (2026-12-29)

New stack `pg-poc-4.2/00`–`09`, tip `90f89f0c7c`. Every landed fix now comes
from `main`, and the PoC copies are gone. To check this, every file each PR
changed was compared between `main` and the tip. The table lists all remaining
differences in production code. Test evidence is in
[MIGRATION-4.2.md](MIGRATION-4.2.md#the-new-stack).

| Landed PR | Still different in the PoC |
|---|---|
| juju/juju#23751 `IIF` | The reserved name `"user"` is quoted in two queries |
| juju/juju#23693 operation sizes | Two numbered placeholders and one path in a comment |
| juju/juju#23807 SSH host keys | One numbered placeholder |
| juju/juju#23784, #23806, #23805, #23683 | Tests only |
| juju/juju#23884 lease fixtures | Numbered placeholders in one test insert |
| juju/juju#24052 removal lifecycle | Later test repairs in the same file |
| juju/juju#23710, #23769 | Tests only; import tests also cover the charm order column |
| juju/juju#23759, #24084 | Nothing |

Schema files moved to #23907's layout. Their content matches `main` apart from
the carried changes below, checked by comparing the assembled SQLite schemas.

Carried because they have not landed:

| PoC commit | Fix |
|---|---|
| `7a7391979c` | U11, squash of juju/juju#24161 at `568fa639fe` |
| `4d398c1f17` | U15 exposure, squash of juju/juju#23723 at `9f8fe0ac5a` |
| `bc12b3226c` | U22 filesystem attachment; the PoC version, because juju/juju#23766 is on hold |
| `267e785841`, `59ebf2f7bf`, `a16f68faed` | U19 latest secret revision, no PR |
| `1263753ba9` | Pending charm order, no PR |
| `8e4b421767` | Ignored constraint errors, no PR |
| `6a13139d49` | Wrapped cancellation, no PR |
| `812fd31271` | Generator writes `gofmt`-clean trigger code, no PR |

Raw placeholders (juju/juju#24054) and the schema layout (juju/juju#23907) are
also carried, as described in MIGRATION-4.2.md.

When one of these lands, replace the PoC commit with the landed version.

## Upstream review status

Branch and finding mappings. Recorded PRs targeted 4.1 until 4.1.0 shipped;
unmerged schema changes now target `main`. Every landed row is in `main`.
"4.2 rebase" means the PoC took the landed version in
[the 2026-12-29 reconciliation](#onto-main-at-a6056f4a692f-2026-12-29).
Consult the branch record and
GitHub before acting on an open row.

| Branch record | Findings | Recorded PR |
|---|---|---|
| [`4.1-sqlite-integers`](upstream/4.1-sqlite-integers/status.md) | U1, U2, U12 | [#23680](https://github.com/juju/juju/pull/23680) |
| [`4.1-binary-key-columns`](upstream/4.1-binary-key-columns/status.md) | U8 | [#23682](https://github.com/juju/juju/pull/23682) |
| [`4.1-model-config-precedence`](upstream/4.1-model-config-precedence/status.md) | U7 | [#23683](https://github.com/juju/juju/pull/23683), merged 2026-11-19; matches the PoC (static comparison 2026-12-29) |
| [`4.1-keymanager-insert-id`](upstream/4.1-keymanager-insert-id/status.md) | U13 | [#23684](https://github.com/juju/juju/pull/23684) |
| [`4.1-controller-node-id-text`](upstream/4.1-controller-node-id-text/status.md) | U3, U5 | [#23685](https://github.com/juju/juju/pull/23685) |
| [`4.1-lease-migration-tests`](upstream/4.1-lease-migration-tests/status.md) | U4 | [#23686](https://github.com/juju/juju/pull/23686) |
| [`4.2-crossmodel-secret-revisions`](upstream/4.1-crossmodel-secret-revisions/status.md) | U11 | [#24161](https://github.com/juju/juju/pull/24161), open against `main`; replaces [#23688](https://github.com/juju/juju/pull/23688), closed 2026-12-17 |
| [`4.1-removal-force-boolean`](upstream/4.1-removal-force-boolean/status.md) | U9 | [#23690](https://github.com/juju/juju/pull/23690) |
| [`4.1-changestream-latest-row`](upstream/4.1-changestream-latest-row/status.md) | X16 | [#23691](https://github.com/juju/juju/pull/23691) |
| [`4.1-blockcommand-order`](upstream/4.1-blockcommand-order/status.md) | U10/X31 | [#23692](https://github.com/juju/juju/pull/23692) |
| [`4.1-operation-query-portability`](upstream/4.1-operation-query-portability/status.md) | X34, X33 | [#23693](https://github.com/juju/juju/pull/23693), merged 2026-11-24; 4.2 rebase |
| [`4.1-objectstore-conflicts`](upstream/4.1-objectstore-conflicts/status.md) | X36 | [#23694](https://github.com/juju/juju/pull/23694) |
| [`4.1-sql-standard-syntax`](upstream/4.1-sql-standard-syntax/status.md) | X37, X38 | [#23695](https://github.com/juju/juju/pull/23695) |
| [`4.1-sql-test-literals`](upstream/4.1-sql-test-literals/status.md) | U6 | [#23696](https://github.com/juju/juju/pull/23696) |
| [`4.1-nullable-primary-keys`](upstream/4.1-nullable-primary-keys/status.md) | U15 (charm keys) | [#23710](https://github.com/juju/juju/pull/23710), merged 2026-11-27; matches the PoC (static comparison 2026-12-29) |
| [`4.1-local-secret-revisions`](upstream/4.1-local-secret-revisions/status.md) | U11 follow-up | [#23720](https://github.com/juju/juju/pull/23720) |
| [`4.1-application-exposure-scope`](upstream/4.1-application-exposure-scope/status.md) | U15 (exposure + combined guard) | [#23723](https://github.com/juju/juju/pull/23723), open against `main` |
| [`4.1-lookup-key-not-null`](upstream/4.1-lookup-key-not-null/status.md) | U17 | [#23724](https://github.com/juju/juju/pull/23724), open against `main` |
| [`4.1-dbaccessor-pool-cleanup`](upstream/4.1-dbaccessor-pool-cleanup/status.md) | U14 | [juju/juju#23726](https://github.com/juju/juju/pull/23726) |
| [`4.1-agentbinary-conflict`](upstream/4.1-agentbinary-conflict/status.md) | U16/X18 | [#23728](https://github.com/juju/juju/pull/23728) |
| [`4.1-lease-pin-conflict`](upstream/4.1-lease-pin-conflict/status.md) | X18 | [#23729](https://github.com/juju/juju/pull/23729), merged 2026-11-16; reconciled locally onto `d380e5e4fb` on 2026-11-18 |
| [`4.1-dbrepl-latest-row`](upstream/4.1-dbrepl-latest-row/status.md) | X16 | [#23730](https://github.com/juju/juju/pull/23730) |
| [`4.1-sequence-upsert-target`](upstream/4.1-sequence-upsert-target/status.md) | X3/X4 | [#23731](https://github.com/juju/juju/pull/23731), merged 2026-11-18; reconciled locally onto `d380e5e4fb`, with Stage 6 fixture adaptations |
| [`4.1-drop-iif`](upstream/4.1-drop-iif/status.md) | X7 | [#23751](https://github.com/juju/juju/pull/23751), merged 2026-12-09; no `IIF` remains in `domain/` on `main`; 4.2 rebase |
| [`4.1-cte-membership-subqueries`](upstream/4.1-cte-membership-subqueries/status.md) | X24 | [#23750](https://github.com/juju/juju/pull/23750), merged 2026-11-13; reconciled locally onto `d380e5e4fb` on 2026-11-18 |
| [`4.1-pr-description-guidance`](upstream/4.1-pr-description-guidance/status.md) | Agent guidance | [#23755](https://github.com/juju/juju/pull/23755) closed without merging on 2026-12-03; deferred by team decision |
| [`4.1-lxd-default-bases`](upstream/4.1-lxd-default-bases/status.md) | U13 follow-up, test diagnostics, dqlite CI | [#23756](https://github.com/juju/juju/pull/23756) |
| [`4.1-migration-snap-retry`](upstream/4.1-migration-snap-retry/status.md) | Migration CI setup | [#23764](https://github.com/juju/juju/pull/23764), merged 2026-12-04 as `4560a88a2ed5d5f0c652e84a0b2ca84bbcb83101`; CI-only, no PoC reconciliation established |
| [`4.1-dqlite-nullable-boolean`](upstream/4.1-dqlite-nullable-boolean/status.md) | dqlite CI coverage | [#23759](https://github.com/juju/juju/pull/23759) merged 2026-12-08; it restores logging and machine state packages to the real-dqlite sweep, not the earlier workaround; 4.2 rebase |
| [`4.1-lease-migration-timestamps`](upstream/4.1-lease-migration-timestamps/status.md) | U4 fixture follow-up | [#23884](https://github.com/juju/juju/pull/23884) merged 2026-12-09; 4.2 rebase |
| [`4.1-raw-sql-placeholders-indirect`](upstream/4.1-raw-sql-placeholders-indirect/status.md) | Removal lifecycle test rewrite | [#24052](https://github.com/juju/juju/pull/24052) merged 2026-12-09; patch-equivalent to the PoC commit; 4.2 rebase |
| [`4.0-machine-provisioner-retry`](upstream/4.0-machine-provisioner-retry/status.md) | Duplicate machine starts | [#24084](https://github.com/juju/juju/pull/24084) merged on 4.0 2026-12-09 and is in `main`; patch-equivalent to the PoC commit; live QA unrun; 4.2 rebase |
| [`4.1-controller-export-null`](upstream/4.1-controller-export-null/status.md) | Controller backup NULL fidelity | [#23765](https://github.com/juju/juju/pull/23765), merged 2026-11-14; reconciled locally onto `d380e5e4fb`, with Stage 6 fixture quoting; revisit markers with the dqlite fix |
| [`4.1-install-dependencies`](upstream/4.1-install-dependencies/status.md) | U18 | [#23838](https://github.com/juju/juju/pull/23838), open against 4.1, and stays there (user decision 2026-12-29) |
| [`4.1-secret-latest-revision`](upstream/4.1-secret-latest-revision/status.md) | U19/X16 | not proposed |
| [`4.1-unitstate-relation-key`](upstream/4.1-unitstate-relation-key/status.md) | U21/X23 | [#23769](https://github.com/juju/juju/pull/23769), merged 2026-11-30; matches the PoC (static comparison 2026-12-29) |
| [`4.1-storage-filesystem-attachment-row`](upstream/4.1-storage-filesystem-attachment-row/status.md) | U22/X16 (latent bug) | [#23766](https://github.com/juju/juju/pull/23766), open against `main`, merge hold |
| [`4.1-x16-grouped-columns`](upstream/4.1-x16-grouped-columns/status.md) | U22/X16 | [juju/juju#23784](https://github.com/juju/juju/pull/23784), merged 2026-12-11; 4.2 rebase |
| [`4.1-boolean-and-aggregate-literals`](upstream/4.1-boolean-and-aggregate-literals/status.md) | U20 | [juju/juju#23809](https://github.com/juju/juju/pull/23809), merged 2026-11-16; reconciled locally onto `d380e5e4fb` on 2026-11-18 |
| [`4.1-controllerupgrader-stream-result`](upstream/4.1-controllerupgrader-stream-result/status.md) | U25 | [juju/juju#23806](https://github.com/juju/juju/pull/23806), merged 2026-12-18; patch-equivalent to the PoC commit; 4.2 rebase |
| [`4.1-ssh-host-key-conflict`](upstream/4.1-ssh-host-key-conflict/status.md) | U24 | [juju/juju#23807](https://github.com/juju/juju/pull/23807), merged 2026-12-18; 4.2 rebase |
| [`4.1-cmr-ingress-order`](upstream/4.1-cmr-ingress-order/status.md) | X17 | [juju/juju#23805](https://github.com/juju/juju/pull/23805), merged 2026-11-23; 4.2 rebase |
| [`4.1-dbrepl-output`](upstream/4.1-dbrepl-output/status.md) | X16 follow-up | [juju/juju#23757](https://github.com/juju/juju/pull/23757) |
| [`4.1-controller-presence-test`](upstream/4.1-controller-presence-test/status.md) | Presence test ordering | [#23885](https://github.com/juju/juju/pull/23885), merged 2026-12-15; a test defect, no PoC counterpart |
| [`4.1-into-4.2`](upstream/4.1-into-4.2/status.md) | Mainline integration | [juju/juju#23775](https://github.com/juju/juju/pull/23775) |
| [`4.2-raw-sql-placeholders`](upstream/4.2-raw-sql-placeholders/status.md) | X1 (raw SQL) | [#24054](https://github.com/juju/juju/pull/24054), open against `main` with conflicts; replaces #24051, closed 2026-12-11 |
| [`4.1-schema-layout`](upstream/4.1-schema-layout/status.md) | Schema source ordering and layout | [#23907](https://github.com/juju/juju/pull/23907), open against `main`; rebased and pushed at `c4dc482eb9` on 2026-12-29; live QA passed 2026-12-30; review and CI remain. Standalone [#23890](https://github.com/juju/juju/pull/23890) closed without merging on 2026-12-04. |

Prepared PR descriptions are in `upstream/<branch>/pr.md`, with replies beside
them. Older drafts are under `archive/pr-descriptions/`.
