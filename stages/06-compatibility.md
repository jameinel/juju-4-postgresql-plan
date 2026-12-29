# Stage 6: task and evidence detail

Read only the selected task, its X*/D* references and relevant evidence.
[Stage 6](06-test-harness.md) owns scope and gating; [OPERATIONS.md](../OPERATIONS.md)
owns commands and evidence requirements. File locations below are entry
points from the 2026-10-25 run; re-grep symbols rather than trusting lines.

## Checkpoint redistribution (2026-12-05)

The local stage tips are `03=b956541b66`, `04=8fa650e1d9`,
`05=430b0bf3f5`, `06=7044bb1a73`, `07=89e6a494f0`, and
`08=09=c86110d274`. The checksum checkpoint moved to Stage 3; ingress
and stream cancellation moved to Stage 5; resource documentation, the
upgrade test skip and the SQLair fixture/transaction regression moved to
Stage 6. All adjacent stage ancestry checks passed, and the top's Git
tree is identical to published `09=95cafa4e25`
(`47862c880ff60a68fcd15217aae0b9ccb90e17dd`). Recovery tags
`pg-poc-before-redistribution-20261205/00` through `/09` preserve every
published tip. No new refs were pushed.

At `09=c86110d274`, ingress state, upgrade completion and stream
cancellation tests passed with `-race` on SQLite, real dqlite
(`dqlite,libsqlite3`) and PostgreSQL. The previously approved
empty-timestamp test skipped on PostgreSQL; the valid-time tests passed.
Ingress service tests also passed with `-race`. Logs:
`/tmp/redistribute-{cmr,upgrade,stream}-{sqlite,dqlite,pg}-20261205.log`
and `/tmp/redistribute-cmr-service-20261205.log`.
The PostgreSQL driver suite passed with `-race` at `03=b956541b66`;
log: `/tmp/redistribute-stage3-driver-pg-20261205.log`. Stage 5 targeted
and SQLite stress results are in [Stage 5](05-queries.md#checkpoint-redistribution-2026-12-05).

The earlier focused and static-analysis results below apply to the
identical pre-redistribution tree at `95cafa4e25`; they were not rerun
in full at the new commit. Remaining fixture/indirect-caller checks, full
backend sweeps, PostgreSQL stress and functional bootstrap remain open.

### Additional fixture checks (2026-12-05)

At `09=c86110d274`, the affected cloud, model-config, migration
controller and model, provisioner controller, and lease-expiry fixtures
passed on SQLite, real dqlite (`dqlite,libsqlite3`) and PostgreSQL, with
`-race`, `-count=1`, a 120-second test timeout and a 150-second outer
timeout.
The selectors were `TestStateSuite/TestAllowCloudTypeIdempotent`,
`TestStateSuite/TestModelConfigAgentStreamAndVersionInConfig`,
`TestMigrationSuite/TestFinalizeAbortedImport`,
`TestMigrationSuite/TestGetMachineInstanceIDs`,
`TestStateSuite/TestGetLokiConfigNullableInsecureSkipVerify`, and
`TestDatabaseStoreSuite/TestExpireLeases`, respectively. All 18
invocations exited zero without skips. Logs:
`/tmp/pg-integration-{cloud,modelconfig,migration-controller,migration-model,provisioner,leaseexpiry}-{sqlite,dqlite,pg}-c861-20261205.log`.
The PostgreSQL runs used `-p 1` per invocation, with exclusive server
access. An invalid-URL probe failed with connection refused as expected,
confirming backend selection; log:
`/tmp/pg-integration-invalid-url-c861-20261205.log`. Remaining
fixture/helper consumers still need checks.

The `domain/network/state` `TestSpaceDeleteSuite` and
`domain/operation/state` `TestStartSuite` also passed on all three
backends with the same race and timeout settings. All six invocations
exited zero without skips. Logs:
`/tmp/pg-integration-{network,operation}-{sqlite,dqlite,pg}-c861-20261205.log`.

### Pre-repair backend sweep (2026-12-05)

Completed at `09=c86110d274`, with exclusive PostgreSQL server access.
The historical 138-package manifest plus its eight additions, excluding
`domain/modelimport`, `domain/modelimport/state/model`,
`internal/migration` and `domain/recovery/state`, yields 142 packages
at this tip. All resolve with `go list`; the C-sorted manifest SHA-256
is `f99885a66f1610123ccf04abb36e5e6789e4d978885879f30d9c4ad2bb733ec2`.
Current tier candidates absent from that historical selection are
non-watcher domain roots and `domain/unitless/state`, whose tests do not
execute SQL. This is a re-sweep, not a complete readiness gate.

Both backends use `GOMAXPROCS=2`, `-race -count=1 -p 4 -parallel 1`,
`-timeout 55m` and a 60-minute outer timeout. PostgreSQL uses untagged
binaries; real dqlite uses `make run-go-tests` and
`dqlite,libsqlite3`. The server reports PostgreSQL 16.15,
`fsync=off`, `full_page_writes=off`, 512 locks per transaction and 112
connections. Existing skips are not assumed approved; compare actual
skip events with the recorded backend-specific reasons. Logs:
`/tmp/pg-poc-c861-{postgresql,dqlite}-sweep-20261205.jsonl`.

| Backend | Passed | Failed | No tests | Test skip events | Exit | Elapsed |
|---|---:|---:|---:|---:|---:|---|
| Real dqlite | 140 | 0 | 2 | 83 | 0 | 6m59s |
| PostgreSQL | 136 | 4 | 2 | 190 | 1 | 13m33s |

Neither run reported a race. The two no-test packages are
`internal/changestream/testing` and `internal/database/testing`; their
consumers ran. Skip counts include parent suites and have not yet been
fully classified. The four PostgreSQL failures are:

- `domain/controller/bootstrap`: two tests expect SQLite-specific
  unique and foreign-key error messages.
- `domain/network/state`: `TestPublicAddressSelection` passes a Boolean
  fixture value to an integer column.
- `domain/removal`: `TestWatchRemovals` uses a double-quoted SQL string
  literal, which PostgreSQL interprets as an identifier.
- `internal/database`: `TestRawNumberedPlaceholderBinding` expects
  SQLite first-appearance binding for `$2, $1`; PostgreSQL binds by
  numeric position.

These are observed test failures, not fixes or final acceptance. The
remaining fixture/indirect-caller audit, skip classification,
PostgreSQL stress and functional bootstrap remain open.

### Sweep fixture repairs (2026-12-05)

Stage 6 `6648b5fbb9` repairs the four failed packages without skips:
controller bootstrap asserts typed primary-key and foreign-key errors;
the network fixture binds an integer origin ID; the removal watcher uses
single-quoted SQL strings; and the raw numbered-placeholder regression
checks each backend's actual out-of-order binding semantics. The
in-order and repeated-parameter checks remain on all backends.

The later stages were restacked without conflicts: `07=6cc263c270`,
`08=09=51a23ec847`. Range-diffs preserve all Stage 7 and 8 commits.
At `09=51a23ec847`, the controller bootstrap, network unit-address,
removal watcher and database migration suites passed with `-race
-count=1 -timeout 120s` on SQLite, real dqlite (`dqlite,libsqlite3`)
and PostgreSQL; no tests skipped. Each run had a 150-second outer
timeout. Logs:
`/tmp/sweep-fix-top-{controller,network,removal,binding}-{sqlite,dqlite,pg}-20261205.log`.

The changed removal watcher also passed 10 race-enabled stress runs per
backend at the same top, with one worker, a 25-second per-run timeout
and a 90-second outer timeout. Logs:
`/tmp/sweep-fix-top-removal-stress-{sqlite,dqlite,pg}-20261205.log`.
Scoped `golangci-lint` passed for the four affected packages. Default
`make pre-check` passed but skipped static analysis; it was not a full
pre-check. Logs: `/tmp/sweep-fix-lint-51a23-20261205.log` and
`/tmp/sweep-fix-precheck-51a23-20261205.log`.

The earlier 142-package sweeps remain evidence for `09=c86110d274`, not
the new tip. Broader coverage, skip classification and functional bootstrap
remain open. The upstream fixture and test-enablement candidates are
recorded in [upstream follow-ups](../UPSTREAM-FIXES.md#test-changes-with-no-upstream-home);
no upstream change is claimed.

### Post-repair backend sweep (2026-12-05)

Completed at `09=51a23ec847` on the same 142-package selection and
backends as the pre-repair sweep above, under the exclusive PostgreSQL
window. The C-sorted manifest SHA-256 remains
`f99885a66f1610123ccf04abb36e5e6789e4d978885879f30d9c4ad2bb733ec2`;
all paths resolve with `go list`. The four deferred import/recovery
packages remain excluded, so this is not a complete readiness gate.
Both backends use `GOMAXPROCS=2`, `-race -count=1 -p 4 -parallel 1`,
`-timeout 55m` and a 60-minute outer timeout. PostgreSQL uses untagged
binaries; dqlite uses `make run-go-tests` and `dqlite,libsqlite3`.
Logs: `/tmp/pg-poc-51a23-{postgresql,dqlite}-sweep-20261205.jsonl`.

| Backend | Passed | Failed | No tests | Test skip events | Exit | Event span |
|---|---:|---:|---:|---:|---:|---|
| Real dqlite | 140 | 0 | 2 | 83 | 0 | 6m38s |
| PostgreSQL | 140 | 0 | 2 | 190 | 0 | 13m24s |

Neither run reported a race. All four packages that failed on PostgreSQL
before the repairs passed. The two no-test packages are
`internal/changestream/testing` and `internal/database/testing`.
At the time of the sweep, skip classification, the fixture and
indirect-caller audit, broader PostgreSQL stress, functional bootstrap and
final acceptance remained open.

#### Sweep skip analysis (2026-12-07)

Matching exact package and test names across the two logs shows that 182
of the 190 PostgreSQL skip events passed on dqlite, and 75 of the 83
dqlite skip events passed on PostgreSQL. Eight test methods skipped on
both. These are event counts, not uniformly leaf tests: the PostgreSQL
count includes a skipped integration suite. Passing on the other backend
does not establish equivalent behavior on PostgreSQL.

| PostgreSQL skips | Events | Classification |
|---|---:|---|
| `domain/schema` dqlite DDL suite | 106 | 102 passed on dqlite; four skipped there too |
| `internal/worker/dbaccessor` | 33 | 32 shared worker/namespace methods skip PostgreSQL; one integration suite requires a real dqlite server |
| `internal/worker/dbrepl` | 23 | SQLite catalog queries |
| `internal/worker/dbreplaccessor` | 4 | SQLite PRAGMAs |
| `internal/database` node manager | 17 | Requires real dqlite |
| Transaction logging | 1 | dqlite driver tracing |
| Key manager contention | 1 | SQLite/dqlite stale-snapshot semantics |
| Upgrade completion | 1 | Empty-string timestamp is not representable on PostgreSQL |
| Other shared skips | 4 | Bootstrap placeholder, two agent-version cases and secret-backend watcher |

The dqlite skips comprise 71 PostgreSQL-only tests without a PostgreSQL
URL, four PostgreSQL-specific schema-change lock/isolation tests, and
the eight shared skips. All 75 backend-specific cases passed on PostgreSQL.
The PostgreSQL run used untagged binaries, so a dqlite build/server skip
does not represent a PostgreSQL test.

The eight shared skipped methods are:

- Two cumulative post-patch DDL checks, one controller and one model:
  no post patches exist to exercise them.
- Two machine-volume trigger checks awaiting multiple-volume attachment
  support.
- The unsupported old agent-version test in each of two model service
  suites, awaiting controller tools metadata.
- A bootstrap initialization placeholder.
- A secret-backend rotation watcher test skipped because renaming fires
  the watcher.

No individual skip was identified as requiring a PoC code change. The
principal coverage caveats are broader: PostgreSQL schema tests passed,
but exercise only selected behavior, not all skipped dqlite schema
checks, notably storage triggers. The 26 PostgreSQL-specific dbaccessor
tests passed, but have not been shown to cover all shared tracker
ownership, cancellation and retry invariants. These gaps should inform
acceptance rather than be treated as equivalent backend coverage.

The excluded `domain/modelimport`, `domain/modelimport/state/model`,
`internal/migration` and `domain/recovery/state` packages are outside
the skip counts. The remaining fixture and indirect-caller audit and
broader PostgreSQL stress are also separate from this classification.
No new tests were run for the skip analysis.

## Native SQLair bindings (2026-12-05)

The local stack uses the SQLair #195 head via the temporary public-fork
replacement documented in [Stage 3](03-driver.md). The previous stage
tips are preserved by `pg-poc-before-sqlair-20261205/00` through `/09`.
The new tips are `03=3eeb933148`, `04=7d031f2e6d`, `05=82a02f8a87`,
`06=de1ac5d4e2`, `07=a2bc78ad7e`, `08=0e892f83f0`, and
`09=95cafa4e25`. The fixture conversion and transaction regression at
`948959de21`, followed by the checksum cleanup at `95cafa4e25`, are
checkpoints, not a completed redistribution to owning stages. At the
2026-12-05 pre-push check, this was local integration, not final
acceptance or publication.

At the tree committed as `09=948959de21`, `go build -v ./...` passed.
With `-race -count=1 -timeout 120s`, the PostgreSQL driver and database
bootstrap suites passed on PostgreSQL. The full `internal/database/txn`
and `core/database/schema` suites passed on SQLite, bundled real dqlite
(`dqlite,libsqlite3`), and with PostgreSQL enabled. The transaction
logging test skipped on SQLite and PostgreSQL for existing
backend-specific reasons; four schema-lock tests skipped on SQLite and
dqlite because they require PostgreSQL. The new SQLair transaction
regression passed on all three backends, and 20 race-enabled SQLite stress
runs passed. A bad PostgreSQL URL produced the expected connection
failure, confirming backend selection.

Focused relation rollback, unit-state, lease, and nullable reprovision
fixtures passed with `-race` on all three backends. Four additional
machine reprovision tests, including rollback and unit data transfer,
passed on SQLite and PostgreSQL; the corresponding real-dqlite selection
also passed, including other matching `TestDetachLostMachineCloudInstance`
tests. The first dqlite command failed before starting tests because make
expanded `$` in the filter; the unanchored rerun passed. Controller-node
address readers and projection metadata, controller/model agent-binary
fixtures, and the reconciled resource import fixture also passed on all
three backends with `-race`. Application charm and exposure fixture
consumers also passed on all three. Logs are
`/tmp/sqlair-core-{sqlite,dqlite,pg}-20261205.log`,
`/tmp/sqlair-txn-stress-sqlite-20261205.log`,
`/tmp/sqlair-focused-{sqlite,dqlite}-20261205.log`,
`/tmp/pg-sqlair-focused-20261205.log`,
`/tmp/sqlair-machine-fixtures-{sqlite,pg}-20261205.log`,
`/tmp/sqlair-machine-fixtures-dqlite-rerun-20261205.log`, and
`/tmp/sqlair-driver-bootstrap-pg-20261205.log`. The additional fixture
logs are `/tmp/sqlair-{application,controller-node,upgrader,resource}-{sqlite,dqlite,pg}-20261205.log`.

The first full `STATIC_ANALYSIS=1 make pre-check` failed its `go tidy`
check because the canonical SQLair checksums remained after the fork
replacement. `go mod tidy` removed only those two unused lines; the
checksum-only follow-up is `95cafa4e25`. The earlier tests remain evidence
for `948959de21`, not an asserted full pass of the new revision. At
`95cafa4e25`, the new SQLair transaction regression passed with `-race`
on SQLite and real dqlite; the PostgreSQL driver, rewrite and transaction
suites passed with `-race`, with the existing PostgreSQL transaction
logging skip. Logs are `/tmp/sqlair-final-txn-{sqlite,dqlite}-20261205.log`
and `/tmp/sqlair-final-driver-txn-pg-20261205.log`. The rerun of
`STATIC_ANALYSIS=1 make pre-check` passed at `95cafa4e25`, including go
tidy, schema checks and txncheck; `govulncheck` was unavailable and
skipped. Log: `/tmp/sqlair-precheck-tidy-20261205.log`.

The direct literal `sqlair.Prepare` search found no raw numbered
placeholders, but dynamic and indirect callers still require audit.
Remaining fixture/helper consumers need targeted validation. Full backend
sweeps, PostgreSQL stress, functional controller bootstrap, and final
acceptance are not established at this revision. The empty-membership
rewrite remains until the separately assigned caller fixes are integrated.

## 4.1 rebuild (2026-12-04)

The local stack is based on upstream `fe1be69516`; Stage 6 is `0a98bfbce9`
and Stage 9 is `0069ff69af`. The earlier `41ce95aba3` replay brought in
relation settings revisions, issued-token expiry, secret reservations,
and recovery changes. The final base adds CLI help and documentation
changes without changing the domain/database source.

The initial PostgreSQL run found a SQLite-only trigger in the relation
sequence rollback fixture, a SQLite-only timestamp function used by
eight unitstate secret reservation tests, and two unit removal assertions
using times outside PostgreSQL's precision. The Stage 6 repairs reuse
the portable trigger and database-time helpers and keep the original
rollback and exact readback assertions. The affected selectors passed
with `-race` at `7c14ba5830` on PostgreSQL and on bundled real dqlite.
PostgreSQL also passed `TestPostgreSQLSuite`, `TestPostgresBootstrapSuite`
and `TestIssuedTokenSuite/TestSecretBackendIssuedTokenWatchIsInsertOnly`.
Full reruns of the three affected PostgreSQL packages passed with `-race`:
relation state (137s), unitstate (95s), and removal model state (254s).
The application and secret state packages passed on PostgreSQL before
the fixture-only repairs.

Static analysis exposed a pre-existing PoC test that unpacked a backend
ID no longer returned by the removal state API. The final change is
test-only and preserves the Kubernetes backend configuration assertion.
The controller removal secret suite passed on real dqlite and PostgreSQL
at `0069ff69af`. The final `STATIC_ANALYSIS=1 make pre-check` passed with
golangci-lint 2.14.0, schema checks, and txncheck. The optional
`govulncheck` step did not run because the tool was unavailable.

The earlier replay passed race-enabled SQLite checks for schema,
import/recovery, and agent bootstrap and focused real-dqlite package
checks for those areas, relation, unitstate, secret, application and
removal state. At `7c14ba5830`, the module compiled, the CLI and
real-dqlite agent built, and CLI tests for the late upstream batch passed.
Regenerating PostgreSQL DDL and export/import/recovery artifacts produced
no further diffs. The cancellation regressions passed 20 race-enabled
stress runs. These are not full sweeps or functional controller runs.
Logs: `/tmp/juju-poc-41ce95aba3-*.log` and
`/tmp/juju-poc-fe1be69516-*.log`.

## 4-1 refresh (2026-11-30)

The restacked Stage 6 is `368c87890b` and Stage 9 is `d7d2c436e9`.
The final tree matches the tested pre-restack `5492292c41`. Relative to
the earlier tested `9ffa9355d9`, only the operation estimator test changed.
The upstream integer relation-key regression uses backend-specific type
inspection and passed on SQLite, real dqlite and PostgreSQL with `-race`.
Nullable Loki, storage status and machine reprovisioning checks passed on
all three backends, including NULL, false and true and both storage status
query paths. The positive nullable Boolean driver regression passed on
real dqlite and PostgreSQL, without a PostgreSQL skip; Stage 5 also passed
the focused real-dqlite consumer checks. Logs are retained in the session
workspace. The shared dqlite library identifies as 1.18.8, but its archive
checksum has not been independently verified.

At `2774da5ace`, the operation-size suite passed on SQLite and real dqlite
but failed two PostgreSQL tests: SQLite-only schema introspection and an
integer Boolean fixture. Stage 6 commit `368c87890b` preserves the full
schema/type and representative-data assertions with backend-appropriate
introspection and a Boolean literal. The complete size-pruning suite then
passed with `-race` on all three backends, at the final tree. Ingress and
egress lexical-order and multiple-CIDR tests passed on all three backends
at `2774da5ace`; the subsequent change only affects the estimator test.
At `2774da5ace`, untagged `generate/pgschemagen`, `core/database/schema`
and `domain/schema` tests passed with `-race`, without PostgreSQL selected;
the generated schema freshness checks passed.

At `d7d2c436e9`, `TestPostgreSQLSuite` passed with `-race` against
PostgreSQL, including controller and model schema creation and object
comparisons. The complete legacy import delta suite also passed with
`-race`, including charm, exposure and integer relation-key conversions.
Neither establishes PostgreSQL model import/export or dqlite recovery.

These are focused checks only. The integration audit, build, static
analysis, stress, full backend suites, upgrade/hash checks and functional
bootstrap remain outstanding at this revision.

## Acceptance gates (D42)

### Runtime-entry gate: before Stage 8 implementation

Complete X37/X38 with their focused regression evidence. Rerun and triage
unexplained status failures; resolve those that block bootstrap or runtime
work. A remaining unexplained failure is not automatically safe to defer.

Run both backend paths for the following areas at the restacked revision:

| Area | Package selection |
|---|---|
| Driver and errors | `internal/database/postgresql`, `internal/database/drivererrors` |
| Schema and harness | `core/database/dialect`, `core/database/schema`, `internal/database`, `internal/database/testing`, `domain/schema/...`, `generate/pgschemagen` |
| Bootstrap | `agent/agentbootstrap`, including `TestPostgresBootstrapSuite` on PG |
| Coordination | `domain/lease/state`, `domain/changestream/state`, `domain/controllernode/state`, `core/watcher/eventsource` |

Expand `domain/schema/...` into individual packages before running. Since
N17, PostgreSQL packages may run in parallel (`-p` up to 8) against a
unit-test profile server; before N17 they had to run one at a time.
Use backend-proof tests and inspect
skip counts; an empty selection or a silently skipped suite is not a pass.
Fixture packages without tests are exercised by their consumers, not
counted as standalone coverage. Record actual build tags to distinguish
SQLite from dqlite; Stage 9 must still validate the real dqlite agent.

### Functional gate: before Stage 9 acceptance/comparison

Also cover the chosen workload, application/machine/provisioner/status/
removal paths, access/key/secret paths, and the dedicated cross-model
regression. The outstanding repairs below remain required where they
exercise these paths; finishing the entry gate does not waive them.
Stage 9 supplies actual controller/lifecycle evidence in addition to unit
checks. Freeze its exact workload-specific package/selectors when the
workload is selected, rather than inventing a complete benchmark here.

### Evidence and scope

Retain known failures and not-rerun packages. PostgreSQL model import/export
and dqlite recovery are deferred, not reported as passing. Shared 4.1 fixes
still require upstream legacy import/export tests (D40).

Before each gate run, record exact selectors, per-package budgets and
approved skips. New blockers return to their owning task; do not silently
weaken the gate. Gates use the N16 tiers and levels: the readiness level
runs tiers A and B in full; do not add packages outside them.

## Static-analysis follow-up (2026-11-18)

The local stack is restacked through `09=a1a9610167`; Stage 6 is
`5ae72ebf74`. All 21 reported findings are repaired in their owning
layers, without suppressions, new skips or production-code changes.
Generated schemas and executable non-test Go code are unchanged from
the earlier sweep revision `68a0a25a99`.

| Check | Findings | Stages | Repair |
|---|---|---|---|
| Package documentation | 4 | 04, 06, 07 | Move package overviews to `doc.go`, retaining the PostgreSQL test namespace/cleanup contracts. |
| `modernize/rangeint` | 2 | 03 | Use integer ranges while retaining five pool reads and three prepared inserts. |
| `sqlclosecheck` | 2 | 04, 06 | Defer row cleanup on assertion failures; retain the explicit checked close before the next iteration. |
| `txncheck` captured mutations | 3 | 03, 05 | Count retry invocations outside the transaction body; reset query result slices/maps at transaction entry. |
| `txncheck` assertions | 10 | 08 | Return bootstrap query errors through initialization and assert captured results afterward. |

Every existing value assertion remains covered. The bootstrap checks still
verify the lease count, controller ID, absent dqlite node/bind fields on
PostgreSQL, model schema selection and resolved dqlite bind address.
The retry test still injects two serialization failures and requires
exactly three attempts. No stock-upstream task or owner branch was changed.

`GOMAXPROCS=2 STATIC_ANALYSIS=1 make pre-check` completed with exit 0 in
418 seconds at `a1a9610167`, including package documentation, schema,
import boundaries, golangci-lint, module tidy, binary fanout and txncheck.
The existing optional `govulncheck` stage was explicitly disabled because
the tool is not installed; this is not vulnerability-scan evidence.
Neither manifests nor generated sources changed during the run.
Log: `/tmp/pg-poc-a1a9-static-analysis.log`.

Focused checks used `GOMAXPROCS=2`, `-race -count=1 -p 2 -timeout 120s`;
PostgreSQL also used `-parallel 1` and the private test URL. Real dqlite
used `make run-go-tests`, `dqlite,libsqlite3` and bundled musl/CGO libraries.

| Backend | Packages passed | Leaf methods passed | Failures / skips |
|---|---|---|---|
| SQLite | 5 | 6 | 0 / 0 |
| Real dqlite | 5 | 6 | 0 / 0 |
| PostgreSQL | 6 | 9 | 0 / 0 |

The shared state selections were
`domain/cloud/state: TestStateSuite/TestAllowCloudTypeIdempotent`,
`domain/unitstate/state: TestCommitHookSuite/TestUpdateSecretsWithExpireTimeOnlyLatestRevision`
and
`domain/removal/state/model: TestApplicationSuite/TestEnsureApplicationOnMultipleMachines`.
SQLite/dqlite also selected `TestCurrentTimestampDefaults` in both
`domain/schema` suites (`TestControllerSchemaSuite`, `TestModelSchemaSuite`)
and `internal/database` selector
`TestBootstrapSuite/TestDqliteInitialiserResolvesBindAddress`.
PostgreSQL instead added the three `internal/database/postgresql`
`TestDriverSuite` methods `TestPreparedStatement`,
`TestSessionRoleSurvivesPoolReuse` and `TestSerializationFailureRetried`,
both `domain/schema: TestPostgreSQLSuite` methods `TestController` and
`TestModel` (which exercise the shared timestamp helper on SQLite and
PostgreSQL), and `internal/database` selector
`TestBootstrapPostgresSuite/TestBootstrapPostgres`.
Logs: `/tmp/pg-poc-a1a9-{sqlite,dqlite,postgresql}-lint-fixtures.log`.

Bounded race stress completed ten runs with zero failures for each of:
SQLite bind-address bootstrap (11s), real-dqlite bind-address bootstrap
(13s), the three changed PostgreSQL driver methods together (12s), and
PostgreSQL bootstrap (16s). Each group used `stress -p 1 -count 10
-failfast -timeout 10s`, `-test.timeout=8s -test.count=1` and outer
`timeout 31s`. The PostgreSQL groups ran sequentially after the focused
checks, with exclusive use of the test server.
Logs: `/tmp/pg-poc-a1a9-{sqlite,dqlite}-bootstrap-stress.log` and
`/tmp/pg-poc-a1a9-postgresql-driver-bootstrap-stress.log`.

The earlier 142-package sweeps below remain revision-specific evidence;
they were not repeated for this documentation/test-only cleanup.
Existing deferred coverage and D54 functional/teardown acceptance remain
unchanged. All ten stage ancestries and recovery tag sets are retained.
Nothing was pushed or published.

## Upstream rebase (2026-11-18)

All ten stage branches were rebased onto upstream `d380e5e4fb` and their
adjacent ancestry verified. The rebase's validated tip was `09=68a0a25a99`;
Stage 6 was `d9583e5686`. The
[reconciliation record](../history/upstream-fixes-2026-12-29.md#poc-reconciliation-onto-d380e5e4fb-2026-11-18)
maps the five landed fixes and removed duplicates. Generated PostgreSQL
schema assets are unchanged. No branches were pushed, owner-held upstream
branches modified, or live controller experiments performed.

### Fixture adaptations

The landed sequence tests exposed SQLite-specific WAL and trigger setup.
Stage 6 `0013861abe` guards WAL setup to SQLite, supplies the equivalent
PostgreSQL suppressing trigger, and makes competing transactions allocate
from the same namespace. The latter establishes a genuine stale-write
conflict on PostgreSQL as well as SQLite/dqlite; unrelated-key writes need
not conflict there. Single/batch affected-row failures, retryability,
contiguous allocations and stored-state assertions remain covered. All
18 sequence methods pass on all three backends without added skips.

The broader PostgreSQL sweep at `09=83d9e6f474` then found the newly landed
controller-export fixture's unquoted `user`. Stage 6 `d9583e5686` quotes
`"user"` on every backend without changing any export assertion. All four
controller-export methods pass on SQLite, real dqlite and PostgreSQL.
Both adaptations are recorded as
[upstream fixture follow-ups](../UPSTREAM-FIXES.md#test-changes-with-no-upstream-home)
for existing H4 shared-suite enablement; no equivalent adaptation was found
in the current owner records/tree, and no new branch was claimed.

### Revision-specific validation

At final tip `68a0a25a99`, `GOMAXPROCS=2 go build -p 2 ./...` passed.
SQLite checks passed with `-race -count=1 -p 2 -parallel 1 -timeout 5m`
for `domain/sequence/state`, `domain/export/state/controller`,
`generate/pgschemagen`, `core/database/schema` and `domain/schema/...`.
This includes schema/generator freshness checks; there was no schema
change to regenerate. The IDE build check also returned success, with
its explicit limited-diagnostics caveat.

Both final-tip 142-package selections started at 21:09 UTC and completed
with exit 0 and no race reports. They use the manifest recipe under
[PostgreSQL re-sweep](#postgresql-re-sweep), excluding `domain/modelimport`,
`domain/modelimport/state/model`, `internal/migration` and
`domain/recovery/state`. The sorted manifest's SHA-256 is
`d08b0919855142a445d1477fe78a2593c638d272668d2e7cbd714e9250cf82ed`.
Each ran with `GOMAXPROCS=2`, `-race -count=1 -p 4
-parallel 1 -timeout 55m` and a 60-minute outer timeout. PostgreSQL uses
untagged binaries and the private test URL; real dqlite uses
`make run-go-tests`, `dqlite,libsqlite3` and bundled musl/CGO libraries.

| Backend | Packages pass / fail / no tests | Test-level skip events | Elapsed |
|---|---|---|---|
| PostgreSQL | 140 / 0 / 2 | 189 | 15m02s |
| Real dqlite | 140 / 0 / 2 | 82 | 6m48s |

Skip counts include skipped parent suites. The two no-test packages are
`internal/changestream/testing` and `internal/database/testing`; their
consumers ran in the selection. These race-enabled sweeps are correctness
evidence, not a performance comparison or D54 acceptance.
Logs are `/tmp/pg-poc-68a0-{postgresql,dqlite}-sweep.jsonl`,
`/tmp/pg-poc-68a0-build.log` and `/tmp/pg-poc-68a0-sqlite-schema.log`.

The complete pre-export-repair sweeps at `83d9e6f474` completed with
PostgreSQL 139 pass / 1 fail / 2 no-test packages (189 test-level skip
events), and real dqlite 140 / 0 / 2 (82 skip events). PostgreSQL's sole
failure was `TestExportOtherNullableColumns` fixture setup, repaired
above; the full export package then passed on PostgreSQL. Those older
sweeps do not substitute for the final-tip runs.

Sequence race stress at `83d9e6f474` completed ten runs with zero failures
on each of SQLite (16s), real dqlite (22s) and PostgreSQL (30s).
The final tip has identical sequence source. Stress selected
`^TestSequenceSuite$/^TestSequence(Allocation|ConcurrentMixed)` using
`stress -p 1 -count 10 -failfast -timeout 20s`, `-test.timeout=15s
-test.count=1` and an outer `timeout 31s`. The PostgreSQL run had exclusive
use of the test server after the sweep. The invalid-URL probe at
`83d9e6f474` failed with connection refused, demonstrating backend
selection rather than a silently passing SQLite fallback.
Logs are `/tmp/pg-poc-83d9-sequence-{sqlite,dqlite,postgresql}-stress.log`
and `/tmp/pg-poc-83d9-backend-proof.log`.

`STATIC_ANALYSIS=1 make pre-check` at `83d9e6f474` exited 2 on four
package comments outside `doc.go`: `core/database/dialect/dialect.go`,
`generate/pgschemagen/main.go`, `internal/database/connsource/connsource.go`
and `internal/database/postgresql/testing/schema.go`. All four are
unchanged from the pre-rebase PoC; they were not repaired as part of this
rebase. Later pre-check stages did not run. Scoped golangci-lint and
txncheck passed for both changed fixture packages.
See `/tmp/pg-poc-83d9-pre-check.log` and
`/tmp/pg-poc-{83d9-sequence,export-fixture}-{lint,txncheck}.log`.

Existing skips and deferred import/recovery coverage remain gaps, not
passes. D54 functional/bootstrap acceptance, the consumer-token finding,
teardown/isolation checks, the four Stage 9 checkpoint redistributions
and publication remain separate work. This rebase does not reopen live
controller access or approve database cleanup.

## Upstream rebase (2026-11-11)

The stack was rebased onto upstream `bd970f693c`; its tip before the
nullable-BOOLEAN integration was `09=75223c9543`. Recovery tags preserve
all prior stage tips. The new base
is **not fully validated or published**.

The newly landed key-manager stale-snapshot regression requires SQLite
or dqlite's write contention; PostgreSQL permits the different-key writes.
With user approval, `06=0717e45d27` skips that test on PostgreSQL, retaining
all original assertions for SQLite and dqlite. The selected test passed on
SQLite and real dqlite (`-race`, `dqlite,libsqlite3`), and was explicitly
skipped on PostgreSQL at `09=1caa2555f3`. Other selected key-manager
PostgreSQL tests passed at that tip.
PostgreSQL serialization retry is separately covered in
`internal/database/postgresql/driver_test.go`; key-manager-specific
PostgreSQL contention is not covered by this skip.

At `09=ebc513b003` before the test-only restack, the full build passed
with `go build -p 2 ./...`. PostgreSQL fresh IAAS and Kubernetes state bootstrap,
and six agent-binary registration tests in each controller/model package
passed with `-race`; the invalid-URL probe failed as expected. Focused
SQLite bootstrap/command suites and dqlite-initialiser tests passed with
`-race`; the pre-existing command test stub was skipped.

PostgreSQL `domain/removal/state/model` `TestCharmSuite` previously
failed `TestCharmScheduleRemoval`: the upstream fixture compares a
nanosecond `s.now` with PostgreSQL's microsecond timestamp; six other
methods passed. Stage 6 `6cf4ccd0e1` uses `DatabaseNow()` for the
scheduled time and preserves the exact equality assertion. At restacked
`09=75223c9543`, all seven methods passed with `-race` on SQLite,
PostgreSQL and real dqlite. Logs are
`/tmp/pg-poc-bd970-removal-charm-postgresql.log`,
`/tmp/pg-poc-charm-time-sqlite.log`,
`/tmp/pg-poc-charm-time-postgresql.log`,
`/tmp/pg-poc-charm-time-dqlite.log` and
`/tmp/pg-poc-bd970-final-keymanager-postgresql.log`.
The earlier final-tip sweeps below did not pass; the later sweeps at
`09=f3340c6710` are recorded under the catalog teardown fix.

### Final-tip sweeps (2026-11-11)

At `09=75223c9543`, the prepared 142-package selection ran separately on
PostgreSQL and real dqlite with `GOMAXPROCS=2`, `-race -count=1 -p 6`,
`-timeout 45m` and a 50-minute outer timeout. Each selection was
precompiled using `-exec /usr/bin/true`. PostgreSQL used untagged
binaries and the test URL; dqlite used `dqlite,libsqlite3` and the
bundled musl/CGO libraries. Both runs completed without race reports.
The four deferred import and recovery packages remained excluded.

| Backend | Packages pass / fail / no tests | Test-level skip events |
|---|---|---|
| PostgreSQL | 138 / 2 / 2 | 189 |
| Real dqlite | 139 / 1 / 2 | 81 |

Skip event counts include any skipped parent suites. PostgreSQL failed
`domain/cloud/state` `TestDeleteCloudWithCredentials` and
`domain/application/state`
`TestGetStorageAttachInfoForStorageInstancesVolume`, both during
cross-schema dependency inspection in teardown with `cache lookup failed
for attribute` (XX000), matching the previously observed concurrent
catalog-DDL failure. Real dqlite failed the known nullable-BOOLEAN
`domain/logging/state` `TestSetLokiConfigInsecureSkipVerifyNil`: a nil
value was read as a non-nil `*bool`.

The PostgreSQL run exited 1 in 18m27s; the dqlite `make` run exited 2
after its underlying tests failed in 7m47s. Structured logs and
compile-only logs are `/tmp/pg-poc-75223c-{postgresql,dqlite}-sweep.jsonl`
and `/tmp/pg-poc-75223c-{pg,dqlite}-precompile.log`. These failures and
skips are not passes; broader rebase checks remain outstanding.

### Nullable BOOLEAN integration (2026-11-11)

The refreshed juju/juju#23759 workaround was integrated on Stage 5 as
`0997c97b74`, `0b54417c0b` and `6630d3b862`; the redundant Stage 6
machine projection commit `635744b351` was dropped with user approval.
At `09=3883b6ce94`, focused logging, provisioner, machine-reprovision and
storage-status checks passed with `-race` on SQLite, PostgreSQL and real
dqlite. The previously failing real-dqlite nil Loki case passed. Logs:
`/tmp/pg-poc-3883-nullbool-{sqlite,postgresql,dqlite}.log`.

The upstream dqlite sentinel was also selected when tagged tests redirected
the suite to PostgreSQL, where its intentionally dqlite-specific expectation
of false for NULL failed. With user approval, Stage 6 `a4d73c395f` skips
only that sentinel on PostgreSQL; its dqlite assertion remains unchanged.
At Stage 6 the `-race` tagged sentinel ran and passed on real dqlite and
explicitly skipped on PostgreSQL. Logs:
`/tmp/pg-poc-nullbool-guard-{dqlite,postgresql}.log`. The restacked
`09=27fd2efa4f` differs from `09=3883b6ce94` only by that guard.

The PostgreSQL catalog-query fix below was integrated afterwards, and the
142-package sweeps were repeated at the restacked tip. The failed bootstrap
remains blocked on Charmhub availability.

### Catalog teardown dependency check (2026-11-11)

The XX000 failure was reproduced with three application and three cloud
test processes; the cloud failure and the earlier sweep failures occurred
inside `outsideDependents`, before the harness's test-schema drop. On
PostgreSQL 16, `EXPLAIN (VERBOSE)` showed the optimizer pushing the
`dep IS NOT NULL` filter into the `pg_depend` sequential scan, invoking
`pg_describe_object` before the joins restrict the rows to the test schema.
Concurrent DDL in unrelated schemas can therefore affect the check.
PostgreSQL's exact server-side call path for the observed error was not
captured.

Stage 6 `0b4dbfbcae` materializes the filtered dependency addresses before
describing them. It does not suppress errors or change the existing handling
of real cross-schema dependents. A regression instruments the description
function to reject an unrelated object while requiring a real outside view
to be reported: the original query failed that test and the new query
passed. The complete PostgreSQL harness suite passed with `-race`; the
previously failing application and cloud cases each completed 150
race-enabled stress iterations, with up to six processes concurrently,
without failures. Logs:
`/tmp/pg-poc-catalog-regression-before.log`,
`/tmp/pg-poc-catalog-final-harness.log` and
`/tmp/pg-poc-catalog-final-{application,cloud}-stress.log`.

Five alternating `EXPLAIN ANALYZE` samples on a small temporary schema
measured the original at 6.5–22.7 ms and the final query at 4.6–7.6 ms.
This limited microbenchmark does not establish full-sweep performance.
An actual outside dependent disappearing while it is being described
remains a separate potential race; this fix does not claim to resolve it.
The restacked `09=f3340c6710` differs from `09=27fd2efa4f` only by this
test-harness fix. At that tip `GOMAXPROCS=2 go build -p 2 ./...` passed;
this build did not regenerate schemas. The PostgreSQL generator freshness
test passed, so schema regeneration was not needed for this change.

At `09=f3340c6710`, the prepared 142-package selection ran separately on
PostgreSQL and real dqlite with `GOMAXPROCS=2`, `-race -count=1 -p 4
-parallel 1`, `-timeout 55m` and a 60-minute outer timeout. Each selection
was precompiled. PostgreSQL used untagged binaries and the test URL; real
dqlite used `dqlite,libsqlite3` and the bundled musl/CGO libraries. The
four deferred import and recovery packages remained excluded.

| Backend | Packages pass / fail / no tests | Test-level skip events |
|---|---|---|
| PostgreSQL | 140 / 0 / 2 | 189 |
| Real dqlite | 140 / 0 / 2 | 82 |

Both sweeps exited zero without race or timeout reports. Skip event counts
include skipped parent suites; skips and deferred packages are not passes.
The approved PostgreSQL key-manager concurrency skip remains. The
dqlite-only nullable-BOOLEAN sentinel is not built in the untagged
PostgreSQL sweep. The previously failing cloud, application and Loki tests,
and the charm-removal fixture test, passed on both backends. The two
packages without tests were `internal/changestream/testing` and
`internal/database/testing`.

The PostgreSQL test events spanned 25m08s; the real-dqlite test events
spanned 10m07s. Logs are `/tmp/pg-poc-f334-{postgresql,dqlite}-sweep.jsonl`
and `/tmp/pg-poc-f334-{pg,dqlite}-precompile.log`. After both sweeps the
database inventory showed no controller, model or test schemas, and no
other sessions. Bootstrap remains incomplete because of the reported
Charmhub outage.

That bootstrap status describes the sweep-time snapshot. Subsequent
[Stage 9 run 5](09-bootstrap.md) bootstrapped PostgreSQL at the same tip;
full functional acceptance remains open on the token/settings mismatch
and teardown/isolation checks.

## Parallel repair run (2026-11-10, in progress)

### Database fixture time helper (2026-11-10)

Stage 6 `306a0ae3cf` adds `internal/testing.DatabaseNow()`, returning
UTC time truncated to microseconds, and migrates ordinary current-time
fixtures introduced by the repair batches. Explicit non-UTC and
precision-boundary fixtures remain unchanged; `NonZeroTime()` is unchanged.

At restacked `09=cb765ceb54`, precompiled race-enabled test binaries ran
252 selected test methods in 31 groups on each of PostgreSQL and real
dqlite (`dqlite,libsqlite3`), with no failures or skips. This includes all
176 status-model methods affected by the shared fixture and consumers of
the other changed shared fixtures. The helper also passed with
`TZ=Pacific/Honolulu`. An invalid PostgreSQL URL failed as expected, proving
backend selection. A second PostgreSQL pass covered 211 methods in 13
groups, and the relation goal-state method passed five consecutive runs.
Real-dqlite stress of `TestWatcherSuite/TestWatchTaskLogs` completed nine
runs with no failures in 30 seconds; an active run was stopped at the
bound. The first stress wrapper rejected the successful run's output
wording; the corrected bounded run supplied the recorded result.

`make pre-check` passed with static analysis disabled by its default; this
is not a full lint result. Selectors and logs are retained in
`~/pg-poc-work/integrator/database-now/`. These focused checks do not
replace the outstanding 142-package re-sweep or the acceptance gates.

Step 0 is complete locally: `06=f4d3cbb673` adds
`DropFailingTriggerSQL` and `DropTriggerSQL`; the restacked tips are
`07=de24e7d3c2`, `08=09=0bb336f089`. The first helper drops the
PostgreSQL trigger function as well as the trigger, allowing recreation;
the second preserves schema-owned functions (X46). Trigger DDL runs
through `database/sql`, not sqlair.

At `09=0bb336f089`, `go build ./...` passed. Full package runs with
`-race -count=1 -p 2 -timeout 120s -v` passed on PostgreSQL (untagged)
and real dqlite (`make run-go-tests`, `dqlite,libsqlite3`):

| Package | PG pass / fail / skip | dqlite pass / fail / skip |
|---|---|---|
| `domain/schema/testing` | 3 / 0 / 0 | 3 / 0 / 0 |
| `domain/controllernode/state` | 37 / 0 / 0 | 37 / 0 / 0 |

The new tests cover unconditional and conditional failure injection,
rollback, repeated drops, recreation and preservation of the schema
trigger function. An invalid-URL probe of
`TestTriggerSuite/TestFailingTrigger` failed with connection refused,
proving PostgreSQL selection. An initial SQLite fallback run also passed
all three helper tests. `make pre-check` passed with static analysis
disabled by the default target; this is not a full lint result.
Logs: `~/pg-poc-work/integrator/step0-{build,pg,dqlite,backend-probe,sqlite,pre-check}.log`.

All six workers are dispatched on GPT-6.1 Terra, each from
`0bb336f0895c27f3eaf2f497e9678f382c030509` in its assigned
`../juju-4-pg-wN` worktree. W5–W6 started after W1 completed and W3
returned its edits for integrator validation. At most four implementation
workers run together; PostgreSQL test invocations remain within N19.

W1's six commits are integrated onto Stage 6 (`06=601211fa8e`), with
`07=cfa63fe52a`, `08=09=33bbe9d88e`. `go build ./...` passed at the new
tip. Both-backend package reruns completed with `-race -count=1 -p 2`
and the handoff's 120 s test timeout:

| W1 package | PG pass / fail / skip | dqlite pass / fail / skip |
|---|---|---|
| `internal/changestream/stream` | 36 / 0 / 0 | 36 / 0 / 0 |
| `domain/ssh/state/model` | 30 / 2 / 0 | 32 / 0 / 0 |
| `internal/worker/changestreampruner` | 3 / 0 / 0 | 3 / 0 / 0 |
| `internal/worker/dbrepl` | 1 / 0 / 19 | 20 / 0 / 0 |
| `internal/worker/dbreplaccessor` | 5 / 0 / 4 | 9 / 0 / 0 |

The PostgreSQL command exited 1 solely for the two reported SSH X18
failures; real dqlite exited 0. The earlier intermittent stream shutdown
failure did not recur, but is retained as a finding. Logs:
`~/pg-poc-work/integrator/w1-{pg,dqlite,build}.log`.
A bounded real-dqlite stress run of
`TestStreamSuite/TestConcurrentWritesAreStreamedAsLatestRows` completed
20 runs with zero failures before the 31 s outer timeout (exit 124);
this is bounded stress evidence, not an ordinary zero-exit test run.
Logs: `w1-stress-build.log`, `w1-dqlite-stress.log` in that directory.

Source commits:
`aeaf9f7019`, `fe0797778e`, `b9481524e4`, `678203c560`, `828c368e3f`,
`e6585b9fb4`. Only test files in the assigned packages changed.
The approved REPL suites are skipped only on PostgreSQL; their manifold
coverage remains enabled.
The clean W1 worktree and branch were removed after integration.

W1 exposed two SSH X18 production failures and one intermittent stream
shutdown failure; see
[the upstream register](../history/upstream-fixes-2026-12-29.md#production-findings-from-parallel-repairs-2026-11-10).
No production fix is approved or included.

W3's frozen six-file application working tree, based on `09=0bb336f089`,
passed full-package integrator validation on both backends: 632 suite
methods passed, none failed or skipped, with `-race -count=1 -p 1`.
PostgreSQL took 1133.253 s and real dqlite took 322.450 s. Logs:
`~/pg-poc-work/w3/parent-application-{pg,dqlite}.log`.

W3's seven root-cause commits are integrated at `06=8496478713`, with
`07=03df000a30`, `08=09=ca4301a672`. The application package tree
matches W3's validated tree exactly. Integrated commits are
`8b1189db74`, `ed4ced01c6`, `0668bcdf63`, `7464de87ac`,
`d4047b2c38`, `92f3c88638` and `8496478713`.
Post-integration verification is incomplete: `make go-build` exceeded
its 8-minute bound while compiling; the full dqlite run exceeded its
14-minute test budget while progressing; the PostgreSQL run was stopped
after progress became too slow to finish within its 25-minute budget.
No application assertion failure was observed in those incomplete runs.
The IDE build reported success with limited diagnostics. After stopping
the other validation jobs, `make go-build` passed; its log is
`~/pg-poc-work/integrator/w3-build-low-concurrency.log`.
Full application retries are now running alone, one PostgreSQL job
(25-minute test budget) and one real-dqlite job (14-minute test budget),
with 90-second progress monitoring and separate
`w3-{pg,dqlite}-low-concurrency.{jsonl,log}` logs.
Logs: `~/pg-poc-work/integrator/w3-build.log`,
`w3-{pg,dqlite}.{jsonl,log}`. Keep the W3 worktree until verification
finishes.

W2's full pre-correction snapshots each finished with 379 passing methods,
two failing constraint assertions and zero skips (PostgreSQL 817.815 s;
real dqlite 274.143 s). `StateBase.CoerceError` deliberately masks driver
types, so the two tests now match precise foreign-key messages instead.
Both corrected tests passed on both backends (PG 5.046 s, dqlite 2.571 s).
This is full-snapshot plus corrected-target evidence, not a single full
pass of the final tree. Eleven commits ending at worker `6e01b1da4c`
are ready for integration. Logs:
`~/pg-poc-work/w2/parent-removal-{pg,dqlite}.log` and
`parent-constraint-{pg,dqlite}.log`.

W4's eight packages all passed on real dqlite at its frozen working
tree (HEAD `4f22469897` plus uncommitted edits):

| Package | dqlite pass / fail / skip |
|---|---|
| `domain/status/state/model` | 176 / 0 / 0 |
| `domain/secretbackend/state` | 53 / 0 / 0 |
| `domain/secret/state` | 142 / 0 / 0 |
| `domain/macaroon/state` | 15 / 0 / 0 |
| `domain/operation` | 11 / 0 / 0 |
| `domain/operation/state` | 159 / 0 / 0 |
| `domain/modelmigration/state/model` | 41 / 0 / 0 |
| `domain/secret` | 21 / 0 / 0 |

The first PostgreSQL run passed secretbackend, macaroon, operation and
modelmigration; status, secret state, operation state and secret exceeded
the 120 s package budget while progressing. These timeouts are
inconclusive, not regression failures. Exhaustive smaller PostgreSQL
groups proved all 176 status-model methods pass in each of two rounds.
Other groups subsequently timed out under increased load; they do not
establish complete repeated secret/operation coverage. Invalid-URL
probes failed in all eight packages, confirming PostgreSQL selection.
Logs: `~/pg-poc-work/w4/parent-all-{pg,dqlite}.log` and
`parent-pg-groups/`.

W6's initial runs also need smaller groups: PostgreSQL network, machine,
relation and unitstate exceeded the short package budget; real dqlite
network and relation did likewise. Access, model state and the domain
root passed on both backends; unitstate passed on dqlite. Two machine
tests failed on dqlite (`CleansFilesystemAndPreservesIntent` and
`CleansVolumeAndPreservesIntent`) because nullable BOOLEAN query results
hit the known dqlite encoding bug. The test queries now cast those fields
to INTEGER, retaining NULL assertions; validation is pending. The
provisioner consumer's nullable-bool scan remains an unverified concern,
not an approved production fix. Logs:
`~/pg-poc-work/w6/parent-all-{pg,dqlite}.log`.

W5 restored the resource-list ordering assertion pending review of its
documented index-association contract. Its grouped PostgreSQL run
reproduced four controllerupgrader stream-parameter failures and the
legacy empty-timestamp upgrade failure. These remain report-only;
neither a production fix nor the proposed timestamp skip is approved.
Numerous other groups timed out, so neither W5 nor W6 has complete
grouped validation. Logs: `~/pg-poc-work/w{5,6}/parent-{pg,dqlite}-groups/`.

All implementation workers are idle with frozen contents. Validation
jobs were stopped after load exceeded 39 and swap filled; lowering each
group runner's concurrency did not recover the already incomplete runs.
These observations do not prove the cause of each timeout. Resume with
the build first, then at most two PostgreSQL jobs and one dqlite job,
monitoring progress; the N19 ceiling is not a throughput guarantee.
No full re-sweep has started.
No branches have been pushed; bootstrap and cleanup remain deferred
under N22.

### Thermal-limited continuation

The user confirmed thermal throttling during extended aggregate `-p 8`
runs. The earlier full-package W3 retries remained incomplete:
PostgreSQL timed out at 1500.372 s; real dqlite was terminated by the
outer bound. Neither is counted as a pass. W3 is being rerun from
precompiled race-enabled binaries built at `09=ca4301a672`, using
46 disjoint groups of at most 20 methods, covering all 632 methods from
the earlier complete passing run. One job per backend runs concurrently,
each with `GOMAXPROCS=2`; compilation used `-p 2` and completed before
execution. Logs: `~/pg-poc-work/integrator/w3-compiled-{pg,dqlite}/`
and `w3-compiled-{pg,dqlite}.log`; manifest `w3-compiled-groups.tsv`.

Both compiled runs completed successfully: on each backend all 46 groups
exited zero, with 632 passing methods, zero failures and zero skips.
The passing method sets match the earlier full run exactly. PostgreSQL
finished at approximately 10:59:30 local time. This completes W3's
post-integration verification.

W2's reviewed test repairs are integrated at `06=61bfd2eaee`,
`07=e267500fd0`, `08=09=0c6250bd3b`. Its removal test tree matches
worker `6e01b1da4c` exactly. The mixed worker commit `ac85980e0f` was
split without rewriting worker history: `bb4ec40957` contains the
PoC-only trigger helper change, and `ea2a3332f2` contains the shared
boolean fixture correction. Other integration commits are
`12bf06e28e`, `6c65f5e1f8`, `1792abeabb`, `53be340e23`,
`b787df58e0`, `1a80a24fb9`, `154caa56d5`, `48f5ab88d5`,
`37c96bd542` and `61bfd2eaee`. The application sources remain identical
across this restack. After W3 completed, `make go-build` passed with
`GOMAXPROCS=2` and `GOFLAGS=-p=2`; both removal race-enabled test
binaries were compiled sequentially before execution.
Removal post-integration validation is running from those binaries on
both backends, in disjoint groups covering all 381 methods. Logs:
`~/pg-poc-work/integrator/w2-build-p2.log`,
`w2-compile-{pg,dqlite}-p2.log`, `w2-compiled-{pg,dqlite}/`;
manifest `w2-compiled-groups.tsv`.

Both compiled removal runs passed all 381 methods in 26 groups per
backend, with zero failures or skips and exact matches to the expected
method set. This completes W2's post-integration verification.

The next W4 batch is queued to start automatically only after both
removal runners have finished. It first compiles all required binaries
sequentially, then runs at most two PostgreSQL groups at a time.
The inventory from W4's complete dqlite run contains 618 unique methods.
Remaining PostgreSQL verification selects 781 method invocations:
two rounds of secretbackend, secret state, macaroon, operation and
operation state, plus one secret-service round. Status-model already
passed twice and modelmigration already passed in full.
Manifest: `~/pg-poc-work/integrator/w4-compiled-pg-groups.tsv`.
Logs will be under `w4-compiled-pg/` and `w4-compiled-pg.log`.

The user subsequently changed incremental validation policy: run checks
for the changed layer and affected fixture/helper consumers, then run the
full agreed selection once per backend at the final restacked tip.
The [handoff validation update](../handoffs/2026-11-10-stage-6-parallel-repairs.md#validation-update-changed-layer-first-full-suite-once)
supersedes older per-worker full-package requirements. Completed W1–W4
coverage is retained, not repeated after unrelated restacks. W5/W6 and
post-integration W4 checks should use affected selectors, with scope
expanded for genuinely shared impacts.

The existing W5 and W6 invalid-URL probe logs confirm all nine and seven
packages respectively failed with connection errors; backend selection
is established, not successful functional validation.

The UTC `DatabaseNow()` helper is a separate follow-up in the
[repair handoff](../handoffs/2026-11-10-stage-6-parallel-repairs.md#separate-follow-up-database-fixture-time-helper).
Complete the existing repair work before that fixture cleanup.

### W4 integrated; changed-layer checks (2026-11-10)

The W4 pre-integration PostgreSQL queue completed all 64 invocations:
781 method passes, zero failures or skips, all exits zero. Together with
the earlier status-model and modelmigration runs, all eight packages'
618 unique methods have passing evidence on both backends. The changed
secret expiry watcher completed three real-dqlite stress runs with no
failures before the intentional 31-second outer timeout (exit 124).
Logs: `~/pg-poc-work/integrator/w4-compiled-pg/results.tsv` and
`w4-secret-dqlite-stress.log`.

Ten root-cause commits were integrated without conflicts:
`0104af5f6d`, `6292cb32d5`, `6c170aa4a3`, `53d3fc725a`,
`4d10e82eda`, `1a53fd6290`, `d24b792afc`, `e3e16386f0`,
`3a31d43367`, `03cd9331d0`. Restacked tips:
`06=03cd9331d0`, `07=83fc7ad519`, `08=09=0a754365e3`.
The eight packages' integrated contents match the frozen worker tree.

At that exact 09 tip, changed-layer validation passed **219 methods per
backend**, in 18 invocations each, with zero failures or skips. The passing
method sets match the selected inventory exactly. Scope includes every
consumer of changed fixtures: all 176 status-model methods use the changed
base setup; other packages select the changed tests and helper consumers,
not unrelated full suites. Counts: status 176, macaroon 11,
secretbackend 14, secret state 10, operation state 5, and one each in
operation, modelmigration and secret service. Race-enabled binaries were
compiled sequentially before the globally two-slot mixed-backend queue.
Each job used `GOMAXPROCS=2`; compilation used `-p 2`. No unrelated
full build or full package sweep was repeated.

Evidence: `~/pg-poc-work/integrator/w4-affected-selectors.tsv`,
`w4-affected-inventory.json`, `w4-tip-targets.tsv`,
`w4-tip-compile-*.log`, `w4-tip-targeted/integrated-{pg,dqlite}/results.tsv`
and `w4-tip-targeted.log`. This completes W4's integration checks, not
the final agreed full sweep.

W5's remaining affected checks reused earlier completed coverage.
CMR offer-fixture consumers passed 19 methods per backend, and the changed
remote timestamp passed one each. PostgreSQL resource fixture consumers
passed four methods. The CMR secret fixture exposed one additional
SQLite-only duplicate-constraint assertion; after matching the specific
PostgreSQL `secret_permission_pkey` as well, all four fixture consumers
passed on both backends. This preserves the state boundary's intentional
driver-error masking. Logs: `~/pg-poc-work/integrator/w5-targeted/` and
`w5-import-fixed/`. W5 has 15 root-cause commits prepared, not integrated.

Two focused contract checks reproduced their original PostgreSQL failures:
`TestResourceSuite/TestListResources` ordering and
`TestRelationNetworkStateSuite/TestGetRelationNetworkIngressSortedOrder`.
The CMR check passed real dqlite; the earlier full dqlite resource group
also passed. Neither assertion was weakened and no production fix was
made. These join the existing controllerupgrader parameter findings and
legacy-empty-timestamp skip proposal for user review.

### W5 integrated; W6 affected checks (2026-11-10)

W5's fifteen commits integrated without conflicts:
`9281dbe007`, `3ea5198180`, `7981608f56`, `0f3aebfa2f`,
`97061eea35`, `ed0de74a01`, `76acf3c533`, `59cdf35528`,
`24633d1b47`, `85dbf94401`, `845439fa58`, `a033cd444e`,
`dfa44478f3`, `4e8fae0802`, `d8c9bcbc44`.
Restacked tips: `06=d8c9bcbc44`, `07=e064f14054`,
`08=09=927fa11f71`. All fourteen integrated test files match the worker
snapshot exactly.

Affected checks at that 09 tip passed **62 methods on real dqlite** and
**61 on PostgreSQL**, with the one known PostgreSQL legacy empty-timestamp
fixture failure (22007). Ten invocations ran per backend; there were no
skips, timeouts, race reports or unexpected failures. Counts:
blockdevice 8, provisioner 5, storage 15, resource 4, upgrade 1,
upgradesteps 4, SSH controller 1, CMR offer 19, remote application 1,
and secret import 4. The unchanged controllerupgrader and ordering
contract failures retain their earlier evidence rather than being rerun
for these test-only commits. No skip was added.

The same globally two-slot queue validated W6's remaining affected tests
from its frozen worker snapshot: **13 passes per backend**, zero failures
or skips, in seven invocations each. Network checks, unique errors and
trigger injection account for five methods; machine foreign-key,
delete-side-effect trigger, abort trigger and nullable-boolean assertions
account for five; unitstate endpoint order accounts for two; relation
timestamp/order accounts for one. Both PostgreSQL multi-statement trigger
bodies executed successfully. The three INTEGER projections retain NULL
assertions and pass on both backends. The PostgreSQL volume-cleanup case
also passes; no nullable-bool production defect is established.

The required PostgreSQL relation run with native `-test.count=5` passed
all five executions. Earlier full access, model and domain runs already
passed on both backends; those were not repeated before W6 commit
preparation. W6 integration checks remain pending at this checkpoint.

Evidence: `~/pg-poc-work/integrator/w5-tip-selector-rules.tsv`,
`w5-tip-w6-targets.tsv`, `w5-tip-w6-compile-*.log`,
`w5-tip-w6-targeted/{integrated,w6}-{pg,dqlite}/results.tsv`,
`w5-tip-w6-targeted.log`, and `w6-relation-count5.{jsonl,log}`.
Compilation finished before any test execution; all jobs used
`GOMAXPROCS=2`, with Go `-p 2` during compilation.

The final sweep manifest is prepared, not executed:
`~/pg-poc-work/integrator/final-sweep-packages.txt`. It reproduces the
original 146-package selection, excludes the four explicitly deferred
packages (`domain/modelimport`, `domain/modelimport/state/model`,
`internal/migration`, `domain/recovery/state`), and retains
`domain/schema/testing`. All 142 remaining paths resolve through current
`go list`; the output is `final-sweep-go-list.txt`. No final-tip full sweep
or bootstrap run is claimed from this preparation.

### W6 integrated; repair batches complete (2026-11-10)

All six repair batches are integrated locally. W6's thirteen integration
commits are `40ff7cb706`, `4621d353d4`, `0d4744cad0`, `2032592a1c`,
`389ac9326e`, `6a6140ade9`, `b1872be5c2`, `682bc1efd5`,
`5500e4dae4`, `1d6c14b08b`, `8712a55006`, `e68252e6cb`,
`3d4afe2592`. There were no conflicts. Unitstate's integration copy
corrects the classification to latent; no worker history was rewritten,
and all ten integrated test files match the frozen worker snapshot.
Final restacked tips: `06=3d4afe2592`, `07=ff77106845`,
`08=09=3a590b446f`.

At that exact 09 tip, `GOMAXPROCS=2 GOFLAGS=-p=2 make --quiet go-build`
passed. The seven affected packages' race binaries were compiled before
execution. W6's **19 affected methods passed per backend**, in ten
invocations each, with zero failures or skips and all exits zero:
network 5, machine 5, access 2, model 2, relation 1, unitstate 2,
domain prepared-statement tests 2. The globally two-slot queue kept the
same execution budget. No earlier layer's unrelated suites were rerun.

Logs: `~/pg-poc-work/integrator/final-stack-build.log`,
`w6-tip-compile-*.log`, `w6-tip-targets.tsv`,
`w6-tip-targeted/integrated-{pg,dqlite}/results.tsv`,
and `w6-tip-targeted.log`. All completed worker worktrees and branches
have been removed; reports and validation logs remain outside the
repositories. Nothing was pushed.

The final 142-package sweep has not started. The single proposed new
skip still needs approval: PostgreSQL cannot represent the legacy empty
timestamp in `TestSetControllerDoneCompleteUpgradeEmptyCompletedAt`.
Confirmed SSH conflict-recovery and controllerupgrader parameter failures
and the two ordering-contract questions also remain explicit user-review
items. No production fix or new skip was added by this repair round.

### User review decisions (2026-11-10, after repair integration)

The following supersede the pending-approval statements above. The reviewed
code changes are saved on `pg-poc/09-bootstrap` at `7e513ceaa8`. These are
checkpoint commits, not a redistribution into their owning stack layers.

- **Empty completion timestamp:** the user approved a PostgreSQL-only skip
  for `TestSetControllerDoneCompleteUpgradeEmptyCompletedAt`. It tests an
  empty string as an already-completed non-NULL marker, not default timestamp
  creation; no historical producer of this value was established. The local
  skip comment calls out the dubious assertion and points to valid-time
  coverage. All three completion cases passed on real dqlite; PostgreSQL
  passed the two valid-time cases and skipped only the empty-string case.
  Saved as `3bbf66fd93`.
- **SSH conflict recovery:** conflict-safe insert followed by reading the
  persisted key is approved. Queue the production repair on Stage 5 and an
  independent upstream breakout, U24 / `4.1-ssh-host-key-conflict`.
  Implementation remains pending.
- **Controllerupgrader stream parameter:** populate the stream directly from
  the Go method argument when building each result, rather than passing it
  through SQL. Preserve the model stream check and controller-store behavior.
  Stage 5 repair and independent upstream breakout U25 /
  `4.1-controllerupgrader-stream-result` are approved but not implemented.
- **Resource lists:** the linkage is by resource name, not index; different
  charm revisions can have different resource names. Preserve the slice-based
  API. Core comments clarify this contract and unspecified order in
  `bcae4d6038`.
  The order-sensitive test repair remains pending; preserve membership,
  multiplicity, resource associations and unit ownership.
- **CMR ingress:** the user chose guaranteed lexical ordering. The local
  production query adds `ORDER BY cidr` (qualified by its table alias), and
  state/service contracts document it. The expanded sorted-order test covers
  mixed IPv4/IPv6 and lexical rather than numeric address ordering. All ten
  ingress getter state cases passed with race detection on each backend;
  all nine mocked service getter cases passed. Egress queries are unchanged.
  Saved as `0de25187bf`; Stage 5 integration remains pending.
  Original upstream intent is not
  established: `4.1-cmr-ingress-order` in UPSTREAM-PLAN.md requires asking
  maintainers whether sorting was strictly intended and reporting their
  response back to the user.
- **Stream shutdown:** IDE debugging confirmed that the retry wrapper
  preserves `context.Canceled`, but applying `errors.Cause` before
  `errors.Is` loses the matching part of the chain. The approved local
  fix (`7e513ceaa8`) checks the full error chain and adds direct/wrapped
  cancellation regressions. The affected suite and bounded race stress
  passed on real
  dqlite and PostgreSQL. Natural failure was reproduced only on PostgreSQL,
  not SQLite/dqlite; the regression injects the wrapped error. The user
  deferred upstream extraction until the future effort to run the upstream
  test suite on PostgreSQL. Do not create a standalone upstream fix now.

Evidence for the local skip and CMR edits is retained under
`~/.copilot/session-state/fbc8c37e-644c-44ad-8442-79c9a7222baf/files/`:
`upgrade-state-skip-{compile,dqlite,pg}.log` and
`cmr-ingress-{state-compile,service-compile,dqlite,pg,service}.log`.
These runs used precompiled race binaries, at most two execution jobs, and
`GOMAXPROCS=2`; compilation used `-p 2` and finished before execution.
The final 142-package sweep has not run. The stream-shutdown finding is
resolved locally as recorded above; stack integration remains pending.
The provisioner nullable-boolean investigation did not establish a
production defect: SQLair maps NULL to false for a plain bool field.

### Resource-list ordering repair (2026-11-10)

Stage 6 `ea288e5fca` removes incidental ordering assumptions from both
resource-list tests. Application and repository resource slices and the
unit slice are compared with `tc.SameContents`. Each unit's resources
are sorted by name before comparing the complete unit records, preserving
membership, multiplicity, resource data and unit ownership. The fixture
has distinct resource names within a unit.

After restacking, `06=ea288e5fca`, `07=96dbb7ed7e`,
`08=18474bf226`, `09=982e0c2fb7`. Range-diff confirms all later commits
are unchanged, including the four Stage 9 review checkpoints. At the 09
tip, the two affected tests each passed five times with `-race` on
PostgreSQL and real dqlite, with no failures or skips. Precompiled
binaries used `GOMAXPROCS=2`, Go `-p 2`, and a 120-second test timeout;
the PostgreSQL invalid-URL probe failed with connection refused as
expected. Logs and compile output are in session
`ef9819ef-16f7-41e1-ad0d-472d923f2889/files/resource-tip-*`.
The 142-package final sweep and Stage 9 checkpoint redistribution remain
pending; this is not final-sweep evidence.

The Stage 6 commit message was amended to remove literal `\n` sequences
and the stack restacked. The replacement commit is `06=555506ac67`;
`07=adfd796cfd`, `08=7ab3de4367`, and `09=06c6cce905`. The old and new
09 trees are identical and range-diff confirms the later commits are
unchanged. The tests above ran at the old 09 revision, not the rewritten
commit.

## Bounded repair tasks

Owner is `pg-poc/06-test-harness` except production SQL (Stage 5) and shared
schema/generator fixes (route to the relevant earlier stage). Each dispatch
selects one issue and named files, not the entire table. Inspect fixtures
and consumers, preserve assertions, then test on both backends. Stop on
unexpected production semantics or unapproved skipping. Classify each
change individually; backend-specific trigger syntax is portability, not
a blanket latent test defect.

Before changing a fixture's binding type, confirm that the declared column
type correctly models the domain (D55). Matching an incorrect declaration
can hide the production defect rather than repair the fixture. Route shared
SQL/schema corrections to their owning stage; ask if this conflicts with a
task's test-only scope. Correct textual representations, including U3/U5's
unsigned node IDs, still require textual fixture binds.

**2026-11-10 assignment.** The re-sweep failures are split by package
into six worker handoffs under the
[parallel repairs handoff](../handoffs/2026-11-10-stage-6-parallel-repairs.md)
(N18). Workers own packages, not rows, so one row can span several
workers:

| Worker | Rows |
|---|---|
| W1 stream fixtures | 06-dialect-fixtures (stream, ssh model, pruner; dbrepl and dbreplaccessor skips, N21) |
| W2 removal model | 06-X23, 06-X25 (`force`), 06-X27 (schedules), 06-X16, 06-X9, 06-DDL, 06-trigger-drop, 06-failure-injection, 06-errors (FK) |
| W3 application | 06-X27 (`since`), 06-order (NULL sort, storage directives), 06-failure-injection, 06-X9, 06-errors (unique), 06-X16 |
| W4 timestamps and `%q` | 06-X27 (status, secretbackend, secret, macaroon, operation), X28, 06-unknown-column (operation, modelmigration), 06-order (secret watcher), 06-status-diagnosis |
| W5 bind types | 06-bind-types, 06-X25 (provisioner), 06-U5, 06-upgradesteps, 06-cmr-updated-at, 06-unknown-column (crossmodelrelation `rowid`), 06-errors (resource FK), 06-order (resource, cmr ingress) |
| W6 errors, triggers and order | 06-constraint-errors, 06-errors (model), 06-failure-injection and 06-fk-check (machine), 06-X29, 06-dialect-fixtures (`domain` root), 06-order (relation, unitstate) |

The integrator updates each row's revision and evidence when it
integrates a worker. 06-X17 is not in the re-sweep failures; 06-test-levels,
06-schema-skip and `domain/recovery/state` are outside this round.

| ID | Scope / required result | Readiness |
|---|---|---|
| 06-X23 | `domain/removal/state/model/secret_test.go`: bind revision IDs as strings to `secret_value_ref` and `secret_deleted_value_ref` TEXT columns if TEXT is the intended domain representation. | Confirm the representation against production writers/consumers first (D55), then verify affected tests. If the schema is incorrect, stop and scope its correction rather than masking it with a fixture conversion. |
| 06-X25 | `domain/provisioner/state/model/state_test.go`: boolean fixtures for `allocate_public_ip` and `read_only`; removal-model `state_test.go`: boolean `force`. | Inspect column/driver representation on both backends, then preserve logical fixture values. |
| 06-X27 | Removal schedule tests, `domain/status/state/model` (48 `Since` round trips) and `domain/macaroon/state`: use microsecond-representable times for round-trip assertions. X28: replace the out-of-range max-int sentinel with a representable bound. | Preserve boundary/ordering coverage; do not merely relax comparisons. Ask if production precision semantics must change. |
| 06-X16 | `domain/removal/state/model/application_test.go`, `TestEnsureApplicationOnMultipleMachines`: `COUNT(*), uuid` without grouping. `domain/application/state/unit_test.go`, `TestUpdateCAASUnitSetsFQDN`: `fa.address, fa.scope_id, COUNT(*)` without grouping. | Preserve the count and selected values; the FQDN test must also reach its repeated-update/idempotence check. Clarify the assertions before choosing grouping versus separate queries. |
| 06-X9 | `CONCAT('application_', ?)` lacks PG parameter type context in both `domain/application/state/application_test.go` and `domain/removal/state/model/application_test.go`. | Choose a portable typed expression or bind the full fixture name; preserve the value. |
| 06-DDL | Removal model `application_test.go` (`TestDeleteCharmReturnConstraintError`) and `unit_test.go` (`TestDeleteUnitWithDanglingCharmReference`): ad hoc tables with `DATETIME` (42704). Corrected 2026-11-10; earlier text placed these in application state. | Use supported test DDL (`TIMESTAMP` proposed); verify time decoding. W2. |
| 06-trigger-drop | Removal model `model_test.go`, `TestIsControllerModelControllerModel`: PG requires `DROP TRIGGER ... ON model`. Corrected 2026-11-10; earlier text placed this in application state. | Use `schematesting.DropTriggerSQL` (Step 0 of the parallel repairs handoff); verify both paths. W2. |
| 06-errors | Removal model FK assertion (`TestDeleteMachineWithForceDoesNotCheckChildMachines`), application unique-index assertions, resource FK assertion, model/model immutable-row assertions. | Test-only (N20): use the `internal/database` constraint helpers where the error is a constraint violation, otherwise match the specific message unanchored (X20/X26). W2, W3, W5, W6. |
| 06-X17 | `domain/model/state/controller/state_test.go`, `TestGetActivatedModelUUIDs`: assert the returned UUIDs with `tc.SameContents`, not by index. The query has no `ORDER BY`, and its only caller (`getWatchActivatedModelsMapper`) uses the result as a set. | Test-only fix committed on Stage 6 as `af63bd985a`; upstream home unassigned. After six failures in ten isolated repetitions before the fix, ten PostgreSQL repetitions and one real-dqlite run passed with `-race` at `09=ff21df57ed` plus this change. The restacked tip `09=45744e912e` has the same source tree. Logs: `sweep-ff21df57ed/model-controller-order-fix-{pg,dqlite}.log`. |
| 06-failure-injection | Removal `relation_test.go`, `relationwithremoteofferer_test.go`; machine `reprovision_test.go`; application `application_refresh_test.go` and `exposed_test.go`; network `space_remove_test.go`: use `schematesting.FailingTriggerSQL`. | Preserve failing operation, condition and rollback checks. Loops drop the trigger with `DropFailingTriggerSQL` on each pass. The machine side-effect trigger gets a test-local backend switch (N18 handoff). W2, W3, W6. |
| 06-X29 | Access `permission_test.go`, `ensurePermission`: predicate-free `LEFT JOIN`. | Determine intended fixture cardinality before selecting the replacement join. |
| 06-U5 | `domain/upgrade/state/state_test.go`: bind node IDs as text. | Defined substitution; preserve IDs and assertions. |
| 06-fk-check | Machine `reprovision_test.go`: SQLite `PRAGMA foreign_key_check`. | Run the assertion on dqlite only: the PostgreSQL schema has no deferrable foreign keys, so a violation fails at the statement. Keep the rest of the test on both backends (N10). W6. |
| 06-status-diagnosis | `domain/status/state/model`: 48 failures, diagnosed 2026-10-26 at `08=c5f185e6f6`: all 48 are X27 round-trip precision assertions (`Since` nanoseconds versus PG microseconds; 27 via `assertStatusInfoEqual`, the rest `DeepEquals` on `Since`). No SQL errors; 125 pass. Production status code has no in-memory comparison of stored timestamps (status history filtering reads the log file). | Not a runtime blocker. Repair with 06-X27: microsecond-representable fixture times, preserving the assertions. |
| 06-schema-skip | `domain/schema` `schemaBaseSuite.SetUpTest`: one blanket `SkipOnPostgreSQL` (added in `09b78ef3a2`, never approved) skips 105 trigger and schema leaf tests on PG at `09=a3818782aa` (93 at the earlier gate). Make them backend-aware: select DDL with `ModelDDLForBackend`/`ControllerDDLForBackend`, make assertions dialect-neutral, and limit skips to genuinely SQLite-only checks with N10 reasons. | Probe at `08=c5f185e6f6` (temporary edit, reverted): trigger suites 51 pass, 2 upstream skips, 8 fail (7 SQLite `datetime()` fixtures, 1 SQLite error text); schema suites 9 pass, 2 upstream skips, 21 fail (`sqlite_master` introspection, SQLite error-text regexes where guard triggers raise the right message, `typeof()`, bool view column scanned as int, SQLite-only DDL in `storage_test.go`). No production defect found. Logs: session `files/d42/schemaprobe/`. Out of scope for the 2026-11-10 parallel round; a separate optional task. |
| 06-test-levels | Script the N16 levels: smoke (fixed core plus the domains touched by a diff), full and readiness (tiers A and B), each run on both backends with per-package logs, pass/fail/skip counts and a known-failure list for readiness. | Defined; selection from N16. Check the tier lists against `go list` when run, so new packages are not missed. |
| 06-test-speed | Cut the per-test PostgreSQL setup cost and allow parallel PostgreSQL packages without changing production `Ensure` (moved from Stage 11). See [06-test-speed measurements](#06-test-speed-measurements). | Parallel packages done (N17, `08=eac5b916c7`): unit-test profile plus a per-process D53 key; see [06-test-speed result](#06-test-speed-result). Per-test cost is unchanged (~0.5 s). Optional follow-ups: move schema drop off the test's critical path; split `domain/application/state` and `domain/removal/state/model`, which bound `-p 8` wall time. A database pool was measured and gives no gain ([database pool PoC](#database-pool-poc), N17). |
| 06-leaseexpiry-db | `internal/worker/leaseexpiry/store.go` runs its own SQL. Exercise expiry against a real controller schema on both backends. | Done in Stage 5 `76aac853dd`: `TestDatabaseStoreSuite/TestExpireLeases` covers expired, future, null-expiry and pinned rows. Full affected packages pass with `-race` on SQLite, real dqlite and PostgreSQL at `09=a3818782aa`; deterministic SQLite tests also cover skew and the equality boundary. |
| 06-dialect-fixtures | Test fixtures built for SQLite that fail on PG before reaching the code under test (sweep 2): `AUTOINCREMENT` in a schema DDL passed by `internal/changestream/stream`, `domain/ssh/state/model`, `internal/worker/dbrepl`, `dbreplaccessor`, `changestreampruner` and `core/database/schema` (`schema.go:42`; 97 failures); SQLite `CREATE TRIGGER` bodies using `OLD`/`NEW` (`domain/machine/state` 21, `domain/access/state`, `domain/recovery/state`, removal model); `sqlite_schema` in `domain`. | Find the shared fixture source first; most are one helper each. Use the harness dialect or `FailingTriggerSQL`; do not skip. The `domain/lease/state` `datetime()` fixtures were fixed in Stage 6 `ebba92514b`; the package passes on PostgreSQL at `09=a3818782aa`. |
| 06-bind-types | Test fixtures binding values the PG driver will not encode (sweep 2): integer to boolean (`domain/blockdevice/state` 6, `domain/storage/state` `persistent` in `base_test.go` `newPersistentModelVolume` and `in_use` in `import_test.go`, both fixtures, checked 2026-11-05); integer to text (`domain/controllerupgrader/state` 4, U5 `domain/upgrade/state`); empty string to bigint (`domain/resource/state` 3). Also X25 (provisioner, crossmodelrelation). | Check each against production first: blockdevice may be a production bind, not a fixture. |
| 06-constraint-errors | `domain/network/state`: PG 23514 (`chk_provider_id_empty`) and 23505 are not mapped to the domain errors the tests expect (8 failures in sweep 2; 4 X20 in the 2026-11-10 re-sweep, plus one trigger test). | Test-only (N20): the tests match SQLite message text, not domain errors. Use `IsErrConstraintCheck`/`IsErrConstraintUnique` and keep the constraint name or wrapping context where both backends report it. W6. |
| 06-unknown-column | Sweep 2 42703 failures: `domain/operation/state` (4), `domain/modelmigration/state/model` (1), `domain/crossmodelrelation` (1). | Triaged 2026-11-10, all test SQL: `%q` makes a string literal an identifier on PostgreSQL (X6, operation and modelmigration; W4), and `ORDER BY rowid` (X31, crossmodelrelation; W5, rewrite through the ordered getter). |
| 06-upgradesteps | `internal/worker/upgradedatabase/upgradesteps` (3 failures in the re-sweep and sweep 2). | Triaged 2026-11-10: fixtures bind `0` to boolean `cloud.skip_tls_verify` (X25); test-only. W5. |
| 06-cmr-updated-at | `domain/crossmodelrelation/state/model`: 16 fixtures bind integer `0` to `relation_status.updated_at` (mainly `package_test.go` `addOfferConnection`). | Bind a time value valid on both backends; confirm no production path writes an integer. |
| 06-order | Tests that depend on row order without `ORDER BY`: `domain/relation/state` goal state (`SameContents` used, but inner slices ordered), `domain/secret` `SecretTriggerSliceAssert`, and both `TestGetEndpointsForPopulatedUnit` / `TestGetEndpointsForUnpopulatedUnit` in `domain/unitstate/state/updateunitports_test.go`. X17 class. | The unitstate query has no ordering and its production caller consumes endpoints as map keys. Both assertions reproduced intermittently on PG; preserve membership and multiplicity with an order-independent check. 2026-11-10 triage: the relation goal-state failure is X27 (timestamp precision), not order; re-run it with `-count=5` after the fix to check inner-slice order (W6). Further cases: application endpoint helpers sort `NULL` differently under `ORDER BY` (`NULLS FIRST`, `Dialect: new`) and storage directives have no `ORDER BY` (W3); resource `ListResources` and cmr `GetRelationNetworkIngress` have no `ORDER BY` (W5; check callers, report any production need); secret revision-expiry changes (W4). |

PostgreSQL import-specific work is deferred: X21 deferral, modelimport
`typeof` checks, and the SQLite trigger in `internal/migration/abort_test.go`.
Do not add skips to upstream tests or silently discard these findings.
If any proves to be on a required runtime path, reconsider its scope with
the user instead of relying on the label "import".

## 06-test-speed measurements

2026-11-05, Stage 6 `7fe0fe0a2c`, PostgreSQL 16.15 in LXD on a 28-CPU
host, `fsync=off`, `full_page_writes=off`, `max_locks_per_transaction=64`
(shared lock table 8,768, X42). The test role has no `CREATEDB`, so
per-test databases or `CREATE DATABASE ... TEMPLATE` are unavailable.
`domain/unitstate/state`: 121 tests, 5 s on SQLite, 59 s on PostgreSQL
(median 0.47 s per test). One model-schema test, measured by phase with a
temporary test (deleted):

| Phase | Time |
|---|---:|
| Admin pool, `CREATE SCHEMA`, namespace pool | ~13 ms |
| `Ensure` of the model DDL (158 patches, ~2,440 statements) | 230–260 ms |
| Same DDL as one multi-statement `Exec` | 210–220 ms |
| N15 dependents check | 50–70 ms |
| `DROP SCHEMA ... CASCADE` | 115–130 ms |
| `TRUNCATE` of all 252 tables (52 hold seed rows) | ~100 ms |

Building schemas concurrently without the D53 lock: two in 244 ms, four
in 359 ms (against ~880 ms serially). Four concurrent drops failed with
53200 (out of shared memory).

Findings: DDL execution on the server, not round trips, dominates setup.
Truncate-and-reseed would save under half the cost and changes test
isolation. Teardown (check and drop, ~175 ms) can leave the test's
critical path. Building ahead or in parallel needs a lock table larger
than the default and a way past the per-database D53 lock for test
schemas. Earlier (2026-10-28): with the D53 lock, three packages in
parallel took 20% longer and small packages about twice as long; without
it, the same three packages peaked at about 80% of the lock table
([08-delete-locks result](08-dbaccessor.md#08-delete-locks-result)).

## 06-test-speed result

2026-11-05, `08=eac5b916c7`, server `lxd36-pgtest` with the unit-test
profile (N17: `max_locks_per_transaction=512`, about 70k lock slots).
16 tier A packages whose serial times sum to 197 s; one database, a
schema per test. "Per-process" is the N17 D53 key derived from the test
process PID; "shared" is the production `juju_ddl` key, which serialises
DDL across all test processes. Each run used one `go test` invocation.

| Run | Wall time |
|---|---:|
| Per-process key, `-p 1` | 208.4 s |
| Per-process key, `-p 4` | 121.1 s |
| Per-process key, `-p 8` | 112.5 s |
| Shared key, `-p 4` | 140.5 s |
| Shared key, `-p 8` | 137.1 s |

Per-package time, seconds:

| Package | `-p 1` | `-p 4` | `-p 8` | Shared `-p 4` | Shared `-p 8` |
|---|---:|---:|---:|---:|---:|
| `domain/network/state` | 84.9 | 92.9 | 98.8 | 96.8 | 116.2 |
| `domain/access/state` | 19.3 | 25.5 | 33.8 | 52.9 | 80.3 |
| `domain/agentpassword/state` | 18.2 | 23.6 | 31.4 | 30.0 | 60.5 |
| `domain/objectstore/state` | 12.1 | 14.9 | 19.8 | 27.9 | 44.3 |
| `domain/controllernode/state` | 7.3 | 9.8 | 14.2 | 17.9 | 45.5 |
| `domain/port/state` | 9.9 | 12.9 | 16.5 | 17.4 | 29.3 |

No run raised 53200. The same five failures (access and network state,
see the sweep 2 rows) occur in every run and predate this work.

Findings: wall time is bounded by the longest package (network, ~85 s
serial), so `-p 8` gains little over `-p 4` for this set; a full tier
A+B run should gain more. With the shared key, each package slows as
others' DDL queues behind the lock, which loses most of the parallel
gain. Per-test keys would add nothing: no tier A test calls
`Parallel()`, so one process builds one schema at a time.

### Database pool PoC

2026-11-05, experimental branch `pg-poc/experiment-db-pool`
(`2e04f6fdd4`, off `09=eac5b916c7`, not on the stack, published). The
branch holds the pool code and `scripts/postgresql-poc/db-pool-bench`
(scripts, package list, results). The pool gives
parallel packages separate catalogs. Each relation user may connect only
to its own database (`pg_hba`) and has no `CREATEDB`, so a pool of N
needs N data-integrators: `di01`..`di08`, co-located with `postgresql`
in `lxd36-pgtest:admin/pgtest`, databases `juju-01`..`juju-08`.
`JUJU_POSTGRESQL_TEST_URL_POOL` names a file of URLs, one per line; each
test process takes the lowest free slot with a non-blocking `flock` on
`<file>.slot-<n>.lock` and uses `urls[slot % N]` for its lifetime. The
pool takes precedence over `JUJU_POSTGRESQL_TEST_URL`.

Run: the 138 sweep 2 packages (117 `domain`, 18 `internal`, 2 `core`,
`apiserver/stateauthenticator`), untagged `go test -count=1 -p 8`,
warm build cache, one invocation per N. Sampler: connections per
database and host load every 5 s. The host has 28 CPUs.

| N | Wall time | Summed package time | `application/state` | Peak connections per database | Peak load |
|---:|---:|---:|---:|---:|---:|
| 1 | 591 s | 4309 s | 560 s | 22 | 16.3 |
| 4 | 566 s | 4036 s | 505 s | 10 | 13.6 |
| 8 | 612 s | 4078 s | 501 s | 5 | 17.5 |

Every run: 99 packages pass and 36 fail, the sweep 2 failures. Two
differ between runs. `domain/model/state/controller`
`TestGetActivatedModelUUIDs` failed at N=8 on result order (06-order).
`domain/status` failed at N=1 in schema teardown: the query listing
objects outside the test schema that depend on it raised `cache lookup
failed for attribute ... (XX000)` while other processes ran DDL in the
same database. That race needs a shared database; the pool avoids it.
This historical suggestion to retry or tolerate XX000 is superseded by the
[catalog-query fix](#catalog-teardown-dependency-check-2026-11-11); do not
silently tolerate an incomplete dependency check.

Findings: the pool does not pay. Separate catalogs cut summed package
time by about 6% and wall time by 0–4%, within noise. At `-p 8` the
wall time is bound by `domain/application/state` (500–560 s, tests run
serially in one process); the next longest is
`domain/removal/state/model` (300–350 s). Against sweep 2 (about 58
minutes serial, one package at a time) `-p 8` on one database is about
6× faster. To go faster, cut per-test cost (schema setup and drop,
about 0.5 s per test) or split the longest packages; more databases
will not. The pool is not pursued (N17).

## Pre-redistribution sweeps (2026-11-10)

At `09=ff21df57ed`, the user approved running the prepared 142-package
selection before the four Stage 9 checkpoints are redistributed. Each
backend ran separately with `GOMAXPROCS=2`, `-race -count=1 -p 6`,
`-timeout 45m`, and an outer 50-minute bound. Tests were precompiled with
`go test -exec /usr/bin/true` before each run; those compile-only outputs
are not test passes. PostgreSQL used untagged binaries with the test URL;
real dqlite used `dqlite,libsqlite3` and the bundled musl/CGO libraries.
Both sweeps completed and exited 1, without race detector reports.

| Backend | Packages pass / fail / no tests | Leaf tests pass / fail / skip |
|---|---|---|
| PostgreSQL | 138 / 2 / 2 | 5326 / 2 / 184 |
| Real dqlite | 139 / 1 / 2 | 5450 / 1 / 81 |

The no-test packages are `internal/changestream/testing` and
`internal/database/testing`. PostgreSQL ran 20:22:49–20:41:09 local
time; dqlite ran 20:45:17–20:52:22. PostgreSQL model import, model import
state, internal migration and recovery state were excluded as previously
deferred. Skips are coverage gaps, not passes.

- PostgreSQL `domain/model/state/controller`,
  `TestGetActivatedModelUUIDs`: the two UUIDs appeared in reverse order
  (06-X17). An isolated `-count=10` rerun produced four passes and six
  failures with the same ordering mismatch.
- PostgreSQL `domain/application/state`,
  `TestGetIAASUnitContextPrivateAddressPrefersIPv4OverIPv6InPublicUnknownBucket`:
  teardown's cross-schema dependency query failed with catalog error
  `cache lookup failed for attribute ...` (XX000), the previously observed
  concurrent-DDL race. The isolated test passed; this does not repair or
  rule out the race.
- Real dqlite `domain/logging/state`,
  `TestSetLokiConfigInsecureSkipVerifyNil`: expected a nil Boolean pointer
  but received a non-nil pointer, including on isolated rerun. This matches
  the known nullable-BOOLEAN issue and pending workaround in
  [UPSTREAM-PLAN.md](../upstream/4.1-dqlite-nullable-boolean/status.md#nullable-boolean-results-in-real-dqlite-domain-tests).

Structured logs, compile output and isolated reruns are in
`~/pg-poc-work/integrator/sweep-ff21df57ed/`. These are failed,
pre-redistribution runs, not final-tip acceptance evidence.

## PostgreSQL re-sweep

2026-11-10, 11:33:35–11:55:25 UTC, at `09=a3818782aa`, Go 1.27.3
linux/amd64, PostgreSQL 16.15 on the `unit-test` profile (`fsync=off`,
`full_page_writes=off`, `max_locks_per_transaction=512`,
`max_connections=100`). One invocation used
`-race -count=1 -p 8 -timeout 45m -v -json`, with no dqlite build tags
and a 50-minute outer timeout. It exited 1 after 21m50s, not due to a
timeout. No race detector reports appeared. This race-enabled run does
not establish whether an uninstrumented run meets the under-15-minute
target.

The selection is the 138-package pool-benchmark manifest at
`2e04f6fdd4:scripts/postgresql-poc/db-pool-bench/packages.txt`, plus the
eight packages below. It was checked against current `go list` results;
`domain/unitless/state` has tests but they use a nil state and execute no
SQL. The original manifest also includes test-only database users and
deferred import tests, so this is a re-sweep, not a readiness gate.

To reproduce the selection from the code repository, follow
[OPERATIONS.md](../OPERATIONS.md) for the profile, safety checks and
progress monitoring. A full sweep needs the shared server to itself
(N19). Set
`LOG_FILE` to a path outside both repositories:

```bash
: "${LOG_FILE:?Set LOG_FILE to a path outside both repositories}"
manifest=$(
  git --no-pager show \
    2e04f6fdd4d9c882aa6be46c764be1bf654c32d7:scripts/postgresql-poc/db-pool-bench/packages.txt
) || exit 1
mapfile -t packages < <(
  {
    printf '%s\n' "$manifest"
    printf '%s\n' \
      agent/agentbootstrap core/database/dialect generate/pgschemagen \
      internal/database/connsource internal/database/drivererrors \
      internal/database/postgresql internal/database/postgresql/testing \
      internal/worker/leaseexpiry
  } | sort -u
)
if [ "${#packages[@]}" -ne 146 ]; then
  printf 'Expected 146 packages, got %d\n' "${#packages[@]}" >&2
  exit 1
fi
unset JUJU_POSTGRESQL_TEST_URL_POOL
JUJU_POSTGRESQL_TEST_URL=$(cat "$HOME/.config/juju-pg-poc/db-url") || exit 1
if [ -z "$JUJU_POSTGRESQL_TEST_URL" ]; then
  printf 'PostgreSQL test URL is empty\n' >&2
  exit 1
fi
export JUJU_POSTGRESQL_TEST_URL
set -o pipefail
timeout 50m go test -json -v -race -count=1 -p 8 -timeout 45m \
  "${packages[@]/#/./}" 2>&1 | tee "$LOG_FILE"
```

Of 146 packages, 108 passed, 35 failed and three had no standalone
tests (`domain/schema/testing`, `internal/changestream/testing`,
`internal/database/testing`). Counting only leaf test outcomes, not
their parent suites, gives 5,139 passes, 333 failures and 170 skips.
The skips include 105 schema tests behind the blanket PG guard
(06-schema-skip), 17 dqlite-only `internal/database` tests, 32
dqlite-only dbaccessor tests and one requiring a dqlite server, 10
`internal/migration` tests and five others. They are coverage gaps, not
passes.
`domain/lease/state` and `internal/worker/leaseexpiry` passed; the
PostgreSQL bootstrap and driver packages passed. Before the run the
database had no other sessions or test/controller/model schemas; no such
schemas remained after the sweep or focused rerun.

| Failing package | Failing leaf tests |
|---|---:|
| `domain` | 2 |
| `domain/access/state` | 2 |
| `domain/application/state` | 14 |
| `domain/blockdevice/state` | 6 |
| `domain/controllerupgrader/state` | 4 |
| `domain/crossmodelrelation/state/model` | 21 |
| `domain/macaroon/state` | 6 |
| `domain/machine/state` | 3 |
| `domain/modelimport` | 9 |
| `domain/modelimport/state/model` | 3 |
| `domain/modelmigration/state/model` | 1 |
| `domain/model/state/model` | 2 |
| `domain/network/state` | 5 |
| `domain/operation` | 1 |
| `domain/operation/state` | 5 |
| `domain/provisioner/state/model` | 5 |
| `domain/recovery/state` | 11 |
| `domain/relation/state` | 1 |
| `domain/removal/state/model` | 47 |
| `domain/resource/state` | 5 |
| `domain/secret` | 1 |
| `domain/secretbackend/state` | 11 |
| `domain/secret/state` | 8 |
| `domain/ssh/state/controller` | 1 |
| `domain/ssh/state/model` | 32 |
| `domain/status/state/model` | 49 |
| `domain/storage/state` | 8 |
| `domain/unitstate/state` | 1 |
| `domain/upgrade/state` | 1 |
| `internal/changestream/stream` | 36 |
| `internal/migration` | 3 |
| `internal/worker/changestreampruner` | 3 |
| `internal/worker/dbrepl` | 19 |
| `internal/worker/dbreplaccessor` | 4 |
| `internal/worker/upgradedatabase/upgradesteps` | 3 |

Most failures fall under the existing fixture, bind, precision, ordering,
constraint and unknown-column tasks above. Import remains deferred.
The 2026-11-10 triage for the parallel repairs handoff classed the
unknown-column, constraint and upgrade-step failures as test-side (see
their rows); `domain/recovery/state` is not yet triaged. Two findings
need particular attention:

- `domain/unitstate/state` previously passed but
  `TestGetEndpointsForUnpopulatedUnit` failed on row order. Its query has
  no `ORDER BY`; the production caller uses the endpoints as map keys.
  A focused `-race -count=10` rerun of both populated and unpopulated
  tests had three failures in 20 PostgreSQL cases (one populated, two
  unpopulated); all 20 SQLite cases passed. Track both assertions under
  06-order rather than assuming insertion order.
- The observed SQLSTATE 42803 failures were in test assertions:
  `TestEnsureApplicationOnMultipleMachines` in removal model, and
  `TestUpdateCAASUnitSetsFQDN` in application state. In the latter, the
  first update returned successfully but the assertion's aggregate query
  failed before the repeated-update/idempotence check. Both are 06-X16;
  this does not establish that the unchecked path passes.

The exact package manifest, structured sweep log, leaf counts and
focused rerun logs are in session `files/pg-sweep-a3818782aa-*` and
`files/pg-sweep-unitstate-order-{postgresql,sqlite}.log`. These results
do not establish a full SQLite/dqlite run or a passed functional gate.

## PostgreSQL sweep 2

2026-11-05 at `08=ba634a0f13`, before the secret and unitstate X16 fixes
and the N17 key. Untagged `go test -count=1`, one package at a time, over
139 packages that use the database test harness (the N16 tiers A and B
plus test-only DB users). About 58 minutes serial. 102 packages pass; 37
fail. Session logs: `/tmp/pgval/sweep/` (temporary; failures only).

Classification by cause (failure counts are tests, not packages):

| Cause | Packages (failures) | Task |
|---|---|---|
| X16 production (42803) | secret (12), secret/state (50), unitstate/state (20), secretbackend/state (13), storage/state (part), removal model (1), application/state (2) | Secret and unitstate fixed in Stage 5 (`5e70fcbc84`, `0ed13ff885`, `3a8f0090c2`); secretbackend and storage by [05-X16-rest](05-queries.md#05-x16-rest-remaining-bare-grouped-columns-done) (`52a0eea6ee`, `640d3bcabf`). Removal and application are the test-side 06-X16 sites. |
| SQLite fixture DDL / triggers (42601) | changestream/stream (36), ssh/state/model (32), dbrepl (19), dbreplaccessor (4), changestreampruner (3), core/database/schema (1), machine/state (3), modelimport (9), modelimport/state/model (3), recovery/state (part), access/state (1) | 06-dialect-fixtures; modelimport and recovery deferred. |
| Bind types (42804, encode plans, 22P02) | crossmodelrelation/state/model (21), provisioner/state/model (5), blockdevice/state (6), controllerupgrader/state (4), resource/state (5), ssh/state/controller (1), storage/state (part) | 06-X25, 06-bind-types. |
| Missing function/operator (42883) | lease/state (4, `datetime`), access/state (1, `text = integer`), upgrade/state (1, U5) | 06-dialect-fixtures, 06-X29, 06-U5. |
| X27 time precision | status/state/model (49), macaroon/state (6), removal model (most of 47), operation (1), operation/state (part), application/state (part) | 06-X27. |
| Unknown column (42703) | operation/state (4), modelmigration/state/model (1), crossmodelrelation (1) | 06-unknown-column (triaged 2026-11-10: test SQL, X6 and X31). |
| Constraint mapping (23514, 23505) | network/state (5) | 06-constraint-errors (test-only, N20). |
| Error text, order, other | model/state/model (2, P0001 text), relation/state (1, order; X27 per the 2026-11-10 triage), domain root (2, `sqlite_schema`), controller/state root, lease/state | 06-errors, 06-order, 06-dialect-fixtures. |
| Not classified | upgradedatabase/upgradesteps (3), internal/migration (3, X21) | Import deferred; upgradesteps: 06-upgradesteps (X25, triaged 2026-11-10). |

Re-run after the Stage 5 fixes, 2026-11-05 at `05=3a8f0090c2`
(`domain/secret/...` and `domain/unitstate/...`, no 42803 left):

- `domain/secret/state`: 8 failures (was 50), all X27 precision of
  rotation and expiry times.
- `domain/secret`: 1 failure (was 12),
  `TestWatchSecretsRevisionExpiryChanges`: the two changes arrive in a
  different order (06-order).
- `domain/unitstate/state`: 4 failures (was 20). A new production defect,
  hidden behind X16 in sweep 2: `setUnitStateRelation` binds Go `int`
  relation IDs to the TEXT column `unit_state_relation.key`, which pgx
  refuses to encode. Stage 5 task 05-unitstate-relation-key.
- Service, modelmigration and root `unitstate` packages pass.

Re-run after 05-X16-rest and 05-unitstate-relation-key, 2026-11-05 at
`09=760f3b675f` (no 42803 left):

- `domain/unitstate/state` and `domain/removal/state/controller` pass.
- `domain/secretbackend/state`: 11 failures (was 13), all X27
  rotation-time `Equal` checks.
- `domain/storage/state`: 8 failures, all test-side: 2 `persistent` and
  2 `in_use` integer fixture binds (06-bind-types), 4 X27 time
  comparisons.

The later [PostgreSQL re-sweep](#postgresql-re-sweep) at
`09=a3818782aa` supersedes this run as the current baseline.

## D42 runtime-entry gate run

2026-10-26 at `08=c5f185e6f6` (05 `79f2e66049`, 06 `c52376b098`,
07 `e0c68da786`). Untagged `go test`, so the SQLite path is mattn SQLite,
not dqlite; Stage 9 still validates the real dqlite agent. Flags
`-race -count=1 -v`; packages run one at a time with a 1500 s cap.
Session logs: `files/d42/{sqlite,proof,pg}/`.

Selection (13 packages): `internal/database/postgresql`,
`internal/database/postgresql/testing`, `internal/database/drivererrors`,
`core/database/dialect`, `core/database/schema`, `internal/database`,
`domain/schema`, `generate/pgschemagen`, `agent/agentbootstrap`,
`domain/lease/state`, `domain/changestream/state`,
`domain/controllernode/state`, `core/watcher/eventsource`.
`domain/schema/...` expands to `domain/schema` plus three fixture packages
without tests. `internal/database/testing` has no tests; its consumers
exercise it.

- **SQLite:** all 13 ok; 246 pass, 0 fail, 47 skip (PG-only suites,
  17 `NodeManagerSuite` tests that need the dqlite tag, 5 upstream skips).
- **Backend proof:** with an unreachable PG URL, 10 packages fail; the
  backend-independent `drivererrors`, `dialect` and `pgschemagen` pass.
- **PostgreSQL:** all 13 rc=0, 0 failures. `TestPostgresBootstrapSuite`
  (2) and `TestFreshStateSuite` (5) pass.

| PG package | Pass | Skip | Skip reason |
|---|---:|---:|---|
| `domain/schema` | 7 | 93 | Blanket unapproved skip; 06-schema-skip. Accepted for this gate as a pass with a known skip gap (user decision, 2026-10-26). |
| `internal/database` | 18 | 17 | `NodeManagerSuite` needs the dqlite build tag. |
| `agent/agentbootstrap` | 8 | 1 | Upstream `TestBootstrapSuite/TestStub`. |
| `core/database/schema` | 22 | 0 | |
| `core/watcher/eventsource` | 26 | 0 | |
| `domain/changestream/state` | 7 | 0 | |
| `domain/controllernode/state` | 37 | 0 | |
| `domain/lease/state` | 12 | 0 | |
| `internal/database/postgresql` | 24 | 0 | |
| `internal/database/postgresql/testing` | 5 | 0 | |
| `generate/pgschemagen` | 10 | 0 | |
| `core/database/dialect` | 2 | 0 | |
| `internal/database/drivererrors` | 4 | 0 | |

Status triage: all 48 `domain/status/state/model` failures are X27 test
precision (06-status-diagnosis); none blocks runtime work. The full
`domain/removal/state/model` run has 47 failures, all mapped to recorded
test-side tasks (see the evidence table). Verdict: the runtime-entry gate
is met. The `domain/schema` skip gap and the test repairs remain open for
the functional gate.

## Latest recorded evidence

The [re-sweep](#postgresql-re-sweep) is the current full PostgreSQL
inventory; the rows below retain useful earlier per-package detail.
Undated rows are a snapshot from an earlier implementation handoff:
`06=eac393da16`, `05=d658b402a6`, `08=2e67edc999`.
The `restack/` run used that 06 tip.
See [history](../history/compatibility.md#historical-runs-and-restacking)
for logs. A missing command/build tag must be recovered before using a
historical pass to accept a new gate.

| Package | PG failures | Disposition |
|---|---:|---|
| `domain/lease/state` | 0 | 2026-11-09 at `09=a3818782aa`, full package with `-race`, no skips; claim and extend use database time. See [05-lease-db-time](05-queries.md#05-lease-db-time-lease-times-from-the-database-clock-done). |
| `internal/worker/leaseexpiry` | 0 | 2026-11-09 at `09=a3818782aa`, full package with `-race`, no skips; the real controller-schema expiry test passes (06-leaseexpiry-db). |
| `internal/changestream/stream` | 36 | 2026-11-09 at `09=a3818782aa`, N16 smoke with `-race`: every failure is the existing SQLite `AUTOINCREMENT` fixture rejected with 42601 (06-dialect-fixtures). Untagged SQLite passes. |
| `domain/objectstore/state` | 0 | Recorded pass. |
| `domain/keymanager/state` | 0 | 2026-10-26 at `08=7dc5b5bbc9`, full package; was 6 (X37, fixed). |
| `domain/storageprovisioning/state` | 0 | 2026-10-26 at `08=7dc5b5bbc9`, full package (659 s). |
| `domain/crossmodelrelation/state/model` | 23 | 2026-10-26 at `08=7dc5b5bbc9`. X37 offer-scope tests pass. Remaining, all test-side or U11: 16 fixtures bind integer `0` to `relation_status.updated_at` (mainly `package_test.go` `addOfferConnection`); 4 X25 `auto_prune` integer fixtures; 2 `instr` (X30, U11 secrets queries); 1 test `ORDER BY rowid` (`offer_test.go`, X31). After U11 was cherry-picked, `TestModelSecretsSuite` passes 29/29 at `08=c5f185e6f6`, so the 2 U11 failures are fixed. |
| `domain/crossmodelrelation` (U11 watcher tests) | 0 | 2026-10-26 at `08=c5f185e6f6`: `TestWatcherSuite/TestWatchRemoteConsumedSecretsChanges*` (2 tests). |
| `domain/secret/state` | 8 | 2026-11-05 at `05=3a8f0090c2`, full package: all X27 rotation and expiry time precision. Was 50 in sweep 2 (X16, fixed by 05-SECRET-X16). |
| `domain/secret` | 1 | 2026-11-05 at `05=3a8f0090c2`: `TestWatchSecretsRevisionExpiryChanges` receives two changes in the other order (06-order). Was 12. |
| `domain/unitstate/state` | 1 | 2026-11-10 at `09=a3818782aa`: unordered endpoint assertion (06-order), reproduced in both populated and unpopulated focused tests. Previously passed at `09=760f3b675f` after `1afd3b9434`; was 4 (relation key), 20 in sweep 2 (X16). |
| `domain/secretbackend/state` | 11 | 2026-11-05 at `09=760f3b675f`: all X27 rotation-time `Equal`. Was 13 (X16, fixed by `52a0eea6ee`). |
| `domain/removal/state/controller` | 0 | 2026-11-05 at `09=760f3b675f`, after `367f754dd6`. |
| `domain/storage/state` | 8 | 2026-11-05 at `09=760f3b675f`: 4 fixture binds (`persistent`, `in_use`; 06-bind-types), 4 X27. X16 fixed by `640d3bcabf`. |
| `domain/agentpassword/...` | 0 | 2026-11-05 after `ada2a852ee` and `283a00f630` (now `fa75871904`), both backends. |
| `internal/migration` | 3 | X21 (2), test trigger (1); PostgreSQL import deferred. |
| `domain/provisioner/state/model` | 5 | X25 fixtures. |
| `domain/provisioner` | 0 | Recorded pass. |
| `domain/modelmigration/state/controller` | 0 | Recorded pass; not proof of full migration support. |
| `domain/removal/state/model` | 47 | 2026-10-26 at `08=c5f185e6f6`, full package without `-race` (1333 s): 326 pass. All test-side, each mapped to a task above: 25 X27 schedule/time round trips; 11 06-X23 (`secret_test.go:299`); 2 06-X25 (`state_test.go` `force`); 2 06-DDL (`DATETIME` in `application_test.go`, `unit_test.go`); 2 06-X9 (`CONCAT`); 1 06-X16; 1 06-trigger-drop; 2 06-failure-injection; 1 06-errors (machine FK message). The older "22 X23" count was a miscount, and the 3 X38 failures are fixed. |
| `domain/status/state/model` | 48 | 2026-10-26 at `08=c5f185e6f6`, full package without `-race` (469 s): 125 pass, 48 fail, all X27 precision (see 06-status-diagnosis). |
| `domain/model/state/controller` | 0 | 2026-11-10 at `09=a3818782aa`. The earlier `TestStateSuite/TestGetActivatedModelUUIDs` order failure remains possible: its query (`WHERE uuid IN (...)`) has no `ORDER BY` (06-X17). |
| `domain/model/state/model` | 2 | 2026-10-27 at `06=e7f3822281`, full package with `-race`: 36 pass. `TestModelSuite/TestCreateModelAndUpdate` and `TestCreateModelAndDelete` match the immutable-row message exactly; PG prefixes `ERROR:` and suffixes the SQLSTATE (06-errors). |
| D42 runtime-entry packages (13) | 0 | 2026-10-26 at `08=c5f185e6f6`; see [D42 runtime-entry gate run](#d42-runtime-entry-gate-run). `domain/schema` has a known skip gap (06-schema-skip). `TestPostgresBootstrapSuite` passes, superseding Stage 8's old operation-4 failure. |

The [re-sweep](#postgresql-re-sweep) supersedes older package outcomes
above. `domain/modelimport` execution stays deferred for the functional
gate.

A package's presence in this evidence inventory does not automatically
make it a prerequisite for every milestone. Apply the D42 entry list above;
record other packages' disposition in the functional gate when its exact
workload is selected.
