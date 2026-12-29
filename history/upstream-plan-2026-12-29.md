# Historical upstream plan before the move to 4.2

Archived on 2026-12-29. This is a historical snapshot, not current
assignments or execution guidance. Use the
[current dashboard](../UPSTREAM-PLAN.md) and its branch records instead.

# Stock upstream Juju 4.1 and 4.2 remaining work

Coordinator dashboard and reservation index for stock-upstream work. Read
[AGENTS.md](../AGENTS.md), the selected `upstream/<branch>/status.md` and the
target checkout's guidance before acting. Use that checkout's build/test
commands, fixtures and environment; PoC backend selection and operating
instructions do not apply. Branch records own execution details; summaries
here are dated snapshots, not live GitHub state or permission to take over
another owner's worktree.

Summary baseline: existing records migrated on 2026-11-11, including
the 2026-11-09 review snapshot and subsequent recorded updates. This
reorganization did not refresh GitHub, CI, QA or branch ownership. See the
dated snapshot below for the subsequent GitHub check.

[PoC plan](../PLAN.md) | [Finding register](../UPSTREAM-FIXES.md) |
[Completed summary](../UPSTREAM-DONE.md) |
[Earlier dashboard snapshot](upstream-plan-before-branch-records-2026-11-11.md)

## Purpose and SQL/schema acceptance

These breakouts bring SQL and schema improvements identified by the PostgreSQL
PoC into stock upstream 4.1 or 4.2, subject to the targeting decision below.
The deliverable is correct, explicit SQL and
appropriately typed schemas running on SQLite and dqlite, not PostgreSQL
support. Do not introduce PostgreSQL-specific SQL, backend switching, runtime
dependencies or a PostgreSQL test-harness requirement into these patches.
Use portable SQL where it expresses the intended behavior on both supported
backends; PostgreSQL can help expose ambiguity, but does not define Juju's
domain semantics.

The separate PostgreSQL test-infrastructure work targets 4.2 (`main`), per
the 2026-12-07 team direction. Its PostgreSQL harness and generated schemas
are explicitly in scope there; they are not requirements for the independent
SQL/schema breakouts described above.

Fix the SQL/schema root cause, not just the Go conversion boundary. A
successful bind, scan or round trip does not establish that the stored type,
query semantics or SQL formulation is correct. Do not preserve an incorrectly
typed column by adding Go formatting/parsing, or hide a type mismatch with a
cast solely to make the current representation work. For example, U21 stores
integer relation IDs as integers; legacy text-key conversion belongs in
import, not in every normal read and write.

Boundary conversions remain appropriate for genuine legacy import/export or
external API compatibility. Documented driver-defect workarounds, such as the
temporary nullable-BOOLEAN casts in the branch records, have a separate rationale and removal
condition; they are not precedent for masking schema defects. This goal does
not turn explicitly scoped tooling, decoding or driver fixes into SQL rewrites.

Before implementing, check that the task's prescribed approach addresses the
underlying SQL/schema issue. PoC implementations are evidence, not mandatory
designs. If a task says to preserve a representation or avoid schema changes
but that appears to leave the root problem intact, stop and ask the user.
Do not silently follow a conflicting prescription or expand the breakout.
Schema changes still require the release-policy and compatibility checks
in the validation guide; this goal does not waive them.

Acceptance requires explaining how the actual SQL/schema change removes the
identified issue, as well as validating behavior on SQLite and real dqlite.
Passing those tests alone does not demonstrate portable SQL: both can accept
the same permissive construct. PostgreSQL execution is optional and available
to resolve uncertain SQL/schema semantics; ask the user when it is needed.
Report it separately and never claim PostgreSQL acceptance or execution from
SQLite/dqlite results.

## Unmerged SQL and schema targeting (2026-12-17)

The user directed that unmerged 4.1 branches with schema changes target
`main` for 4.2. Leave branches without schema changes as possible 4.1.1
work, including SQL-only changes; eligibility is not a decision to merge
or a waiver of compatibility, review or QA.

The recorded schema-changing scopes include
[#23688](https://github.com/juju/juju/pull/23688),
[#23723](https://github.com/juju/juju/pull/23723),
[#23724](https://github.com/juju/juju/pull/23724) and
[#23766](https://github.com/juju/juju/pull/23766). Their PRs still targeted
4.1 at the 2026-12-17 snapshot; this decision does not itself retarget
them. Confirm each actual diff, owner and current target before coordinating
the move. Preserve #23766's merge hold and the exposure/lookup combined
guard. #23907 already targets `main`.

For each move, coordinate with the owner, refresh `main`, rebase the branch,
review the resulting diff and repeat applicable validation and functional
QA. A GitHub base change alone does not rebase or validate it. Obtain
separate approval before pushing or changing a PR; do not modify an owner's
worktree or release its reservation by implication. Schema-less candidates
remain subject to a separate 4.1.1 release decision.

## Working agreement

- Do not use Node.js (`node`) or Perl (`perl`) in this workflow, including
  ad hoc file-editing or validation scripts. Use direct file tools and
  repository-provided tooling instead.
- Refresh and record the target upstream base (`B`): 4.1 for eligible
  4.1.1 candidates and `main` for work directed to 4.2, regardless of an
  existing branch's name. Check current code and existing reviews for
  completed work before implementing anything.
- Start each independent branch from `B`; continue open reviews on their
  existing branches. Do not duplicate landed work or reuse its branch for
  unrelated follow-ups. The charm/exposure and #23756/#23759 stacks are
  documented exceptions.
- Dedicated worktrees are allowed. Assign one branch/worktree per owner;
  never switch, reset or rebase another owner's checkout. A worktree's
  presence does not imply permission to modify it.
- Place new worktrees under the primary checkout's `.worktrees/`. Share
  existing dependencies with a `_deps` symlink to `../../_deps` from a
  direct child worktree; do not redownload them unnecessarily.
- `go` is a snap on this host. Never redirect its output, or the output
  of `make` targets that run it, straight to a file: AppArmor silently
  discards it, and the exit code is unaffected. Pipe instead, for example
  `set -o pipefail; go test ... 2>&1 | tee "$LOG"`.
- Keep one review concern per branch. Multiple commits are fine when they
  serve that concern. Shared generated files are an integration conflict,
  not automatically a reason to stack independent reviews.
- Implement using the APIs, schema layout, helpers and test infrastructure
  present in the target branch. Missing helpers require a small local
  solution or clarification, not dependencies on another project.
- Stop for unresolved behaviour, unexpected dependencies or ownership
  conflicts. Do not weaken tests to make a patch pass.

For dispatch and validation details, read the
[breakout validation guide](../.github/skills/upstream-breakout/references/validation.md)
when starting or reviewing implementation work.

## dqlite 1.18.8 verification and cleanup plan (2026-11-30)

Proposed coordination work, not a reservation or completed validation.
At local `4.1=96b6d6f80d`, #23945 changes the dqlite source tag from
`v1.18.6` to `v1.18.8` in the build and snap; `57ae81ed04` updates the
cached dependency archive hashes. The `v1.18.8` tag `09b5feb62e4d` has
the merges of canonical/dqlite#883, canonical/dqlite#918 and
canonical/dqlite#920 as ancestors. This establishes source inclusion,
not the version actually linked by a particular test or build. #23974
removed the keymanager negative sentinel, but left the insert/lookup
workaround and its reference to that test in the source.

Before assigning or changing an owner-held branch, coordinate with its
owner and check the current PR and 4.1 base. Do not close a task, remove
coverage or publish changes solely because a dependency was bumped.

### Initial local probes (2026-11-30)

This snapshot predates the subsequent PoC rebase and cleanup.

At stock `4.1=96b6d6f80d` and PoC `09=893eb9105d`, the shared amd64
`_deps/dqlite-deps-4.0-amd64/libdqlite.a` contains the version string
`1.18.8@09b5`; its header says 1.18.8 and the library's SHA-256 is
`0b6bf36bf47870ffc532b465081699e5d9846043065e8fd23d6a8324ec788927`.
This identifies the local artifact but does not independently verify the
published archive checksum. The PoC shares that `_deps` directory.
The `make run-go-tests` output confirms the dqlite build tags; its Makefile
selects the shared paths. No dependencies were downloaded or replaced.

The two PoC defect-expecting sentinels deliberately fail with this library:
the uncast NULL BOOLEAN returned `nil`, not false, and the `RETURNING`
stale-snapshot query returned `database is locked`, not `_sqlair_0`.
The separate existing insert/lookup keymanager retry test passed. These
observations justify follow-up, not removal: the old `RETURNING` sentinel
does not assert error identity or exercise the complete positive contract.
Both negative sentinels remain in the PoC stack and will fail until properly
replaced or reconciled.

On stock 4.1, the keymanager concurrent-write, sequence stale-snapshot,
logging nil-Loki, two machine reprovisioning and controller Boolean/timestamp
export tests passed on both SQLite and real dqlite with `-race -count=1`.
The export tests still use their NULL markers, and the sequence test uses
the current checked upsert/lookup; neither validates removing those
workarounds. The PoC and stock probes used Go 1.27.4. Logs and exact
selectors are in this session's `files/dqlite-existing-sentinels.log`,
`files/stock-dqlite-focused.log` and `files/stock-sqlite-focused.log`.
PostgreSQL, the other `RETURNING` cases, #920's separate failure path,
SQLair row-iteration errors, full suites and functional QA remain untested.
No branch, PR, schema or workaround was changed.

### Remaining verification

1. **Prove the binary under test.** Pin the refreshed 4.1 commit and
   architecture; record dqlite and go-dqlite/SQLair versions, archive
   checksum/provenance and build flags. `dqlite-install-if-missing` only
   checks for an existing directory, so a shared `_deps` can silently
   retain an older library. Verify the actual linked artifact; if provenance
   is uncertain, use an isolated verified build/dependency directory without
   replacing shared dependencies. An untagged SQLite run or a reference
   snap is not real-dqlite evidence.
2. **Verify `RETURNING` and errors.** Restore or adapt the deleted
   stale-snapshot reproducer as a *positive* regression, not a test that
   expects the old bug. Exercise real dqlite through Juju's actual
   database/sql and SQLair paths, direct and prepared statements where
   relevant: successful returned IDs, zero rows, constraint failure and
   stale-snapshot/busy conflict. Assert error identity and retryability,
   not merely absence of `_sqlair_0`; verify transaction retry and no
   partial effects. Cover SQLite and, for PoC changes, PostgreSQL too.
   Test #920's busy/nonempty-tail path separately. Audit other callers.
   The sequence allocator also depends on SQLair row-iteration error
   propagation on SQLite; investigate and test that independently before
   considering its checked upsert/lookup replacement. Keep zero-count,
   namespace, contiguous allocation, rollback and suppressed-write checks.
   For keymanager preserve existing-key behavior, unknown-algorithm errors
   and the no-stale-ID guard; never restore `LastInsertId`.
3. **Verify nullable values.** Test uncast NULL/false/true Boolean and
   NULL/set timestamp results through real dqlite and SQLite, including
   production Loki, storage status, machine and export consumers. #23759
   landed as CI-only coverage; its earlier casts and sentinel are not in
   the final diff. Replace defect-expecting coverage with positive
   regression tests before removing any remaining workaround.
   Review controller and model export NULL markers individually, retaining
   backup format, null fidelity and generator consistency. Exercise
   import/restore where supported; lease rows are exported but not restored.
   Test the PostgreSQL path separately when reconciling the PoC.
4. **Review X25 separately.** `constraint.allocate_public_ip` is `INT`
   in an existing `STRICT` SQLite table; SQLite rejects `BOOLEAN` in such
   tables. The user prefers retaining existing STRICT tables, without
   extending STRICT to other SQLite tables as part of this work. The old
   instruction to change this column directly to `BOOLEAN` is therefore
   not executable as written. The PostgreSQL override supplies its Boolean
   type; the export generator independently sees SQLite `INT` and emits
   `*int64`. The user deferred logical-type mapping and export redesign
   for this refresh. Keep the existing override and export representation;
   this does not block the restack. Boolean/null is a candidate for a future
   4.1 export format, while 4.0 integers need conversion; do not treat that
   candidate as an approved format change. Before later implementation,
   check release/upgrade and schema-hash policy and agree representation
   and compatibility for existing exports. Retain existing coverage.
5. **Decide per workaround.** Record revision-specific results, remaining
   dependencies and a keep/remove decision in the owning records. Separate
   independent upstream fixes from PoC-only residuals. Failures or unknown
   library provenance keep the corresponding workaround in place; preserve
   positive coverage and do not weaken tests. Follow the
   [PoC integration plan](poc-plan-2026-12-29.md#41-refresh-and-workaround-review-2026-11-30)
   only after coordination. Publication and PR changes need separate approval.

## PostgreSQL fixture follow-up (2026-11-18)

The PoC rebase onto upstream `d380e5e4fb` retains the landed sequence
allocator from juju/juju#23731. Its new stale-snapshot and suppressed-write
tests use SQLite-only PRAGMA/trigger fixtures. PoC Stage 6 `0013861abe`
adapts them without skips and passes the complete sequence package on
SQLite, real dqlite and PostgreSQL.

No equivalent adaptation was found in the sequence or PostgreSQL
test-infrastructure records/current tree. This belongs to the existing
H4 shared-suite enablement scope, not a new stock-backend correctness fix
or a duplicate branch reservation. Port it with the independent branch's
central backend-selection APIs; do not import PoC ancestry/runtime code.
The [finding register](upstream-fixes-2026-12-29.md#sequence-fixture-portability-follow-up-2026-11-18)
owns the details. The active PostgreSQL owner's dirty record was preserved.
No upstream extraction or publication was performed.

The broader re-sweep also found a newly landed juju/juju#23765 fixture
using unquoted `user`. The portable `"user"` spelling retains all NULL
fidelity assertions and belongs to the same enablement follow-up (or an
independent shared test-SQL cleanup), not a new export-format change.
See the [export fixture finding](upstream-fixes-2026-12-29.md#controller-export-fixture-follow-up-2026-11-18)
for provenance and revision-specific evidence.

## Breakout claims

Reservations are serialized by the coordinator. Re-read this index and
the branch record before reserving; the claim is not permission to alter
another owner's worktree. Record the owner and record link here before
starting. Keep paused/blocked work claimed. Release or transfer only with
the owner's or user's authorization. Base, worktree, head, progress and
next actions belong in the branch record, not this table.

| Task record | Owner/session |
|---|---|
| [`4.1-dqlite-ha-teardown`](../upstream/4.1-dqlite-ha-teardown/status.md) | `f17415ed-fce5-4bac-9da3-7ad9704939a2` (user-directed reproduction, 2026-12-09) |
| [`4.1-sqlair-query-pilot`](../upstream/4.1-sqlair-query-pilot/status.md) | `8e05f332-d625-426f-9c20-17420160bc72` (pilot reservation, 2026-12-05) |
| [`4.1-raw-sql-placeholders`](../upstream/4.1-raw-sql-placeholders/status.md) | `209582e1-3544-4cdb-bcf3-cb554929bf87` (reservation, 2026-12-04) |
| [`4.1-raw-sql-placeholders-indirect`](../upstream/4.1-raw-sql-placeholders-indirect/status.md) | `209582e1-3544-4cdb-bcf3-cb554929bf87` (reservation, 2026-12-04) |
| [`4.2-raw-sql-placeholders`](../upstream/4.2-raw-sql-placeholders/status.md) | `232d3a7c-b42f-4cb3-96e6-cebc7a0ecd73` (user-directed takeover, 2026-12-11) |
| [`4.1-boolean-and-aggregate-literals`](../upstream/4.1-boolean-and-aggregate-literals/status.md) | `9c43947c-a0e6-40c2-a3dc-af93e0bbe9a8` (authorized takeover, 2026-11-12) |
| [`4.1-cmr-ingress-order`](../upstream/4.1-cmr-ingress-order/status.md) | `a738cfe3-142f-4810-a9ec-22d6556fb5ec` (authorized takeover, 2026-11-16) |
| [`4.1-controller-presence-test`](../upstream/4.1-controller-presence-test/status.md) | `df17884f-b667-42da-a8d1-e4b4f898678d` (reservation); authorized follow-up `52899ed5-0213-4e1e-b5fd-de434c656882` |
| [`4.1-controllerupgrader-stream-result`](../upstream/4.1-controllerupgrader-stream-result/status.md) | `533e88e8-ff4b-44c8-82d0-d01fac7ff80b`; authorized review follow-up `17daff25-b14a-4ac3-a5f7-bcf4c44ab416` |
| [`4.1-install-dependencies`](../upstream/4.1-install-dependencies/status.md) | `07dde829-85a3-4c53-9fd0-e784ccd783db` (authorized takeover, 2026-11-18) |
| [`4.2-postgresql-tests`](../upstream/4.2-postgresql-tests/status.md) | `4b0c0c9d-3004-473a-8657-65da19cad31b` (user-directed transfer, 2026-12-07); [4.1 history](../upstream/4.1-postgresql-tests/status.md) |
| [`4.1-schema-dependency-order`](../upstream/4.1-schema-dependency-order/status.md) | `298b7b55-c2d5-4ee7-ba8c-573f1ced04fc`; authorized review follow-up `da709086-878a-463e-988a-dd325a2f386f` |
| [`4.1-schema-layout`](../upstream/4.1-schema-layout/status.md) | `da709086-878a-463e-988a-dd325a2f386f` (authorized takeover, 2026-11-19) |
| [`4.1-postgresql-tests-ci`](../upstream/4.1-postgresql-tests-ci/status.md) | `0ec926e6-3858-4f43-bc9c-658024127e88` (reserved, no CI implementation) |
| [`4.1-postgresql-tests-integration`](../upstream/4.1-postgresql-tests-integration/status.md) | `0ec926e6-3858-4f43-bc9c-658024127e88` (reserved, no combined fixes) |
| [`4.1-ssh-host-key-conflict`](../upstream/4.1-ssh-host-key-conflict/status.md) | `dbd7747e-8c2d-4b78-8994-1cd20589b8ab` (authorized takeover, 2026-11-12) |
| [`4.1-storage-filesystem-attachment-row`](../upstream/4.1-storage-filesystem-attachment-row/status.md) | `fc0b395c-35d9-4277-ba1d-3bc4779db286` |
| [`4.1-unitstate-relation-key`](../upstream/4.1-unitstate-relation-key/status.md) | `750b409e-35d5-4196-9b64-56ee36a49f56` |
| [`4.1-x16-grouped-columns`](../upstream/4.1-x16-grouped-columns/status.md) | `48eb9888-f082-47eb-a43f-75ac280c4a3e` |
| [`4.1-lease-migration-timestamps`](../upstream/4.1-lease-migration-timestamps/status.md) | `3affe058-7602-478e-8c64-1de89f410003` (reservation); authorized review owner `97f3867c-9eb3-49b2-b87e-97947334c78b` |
| [`dqlite-returning-errors`](../upstream/dqlite-returning-errors/status.md) | `5c146e30-8df6-4d36-b037-f217ca4b7036` (keymanager follow-up, 2026-11-30) |
| [`sqlair-agent-guidance`](../upstream/sqlair-agent-guidance/status.md) | `7bbea3b5-54ae-4766-8d29-6c2f341eda69` |
| [`sqlair-dollar-placeholders`](../upstream/sqlair-dollar-placeholders/status.md) | `7bbea3b5-54ae-4766-8d29-6c2f341eda69` (authorized takeover from `020f1b3f`, 2026-11-14) |
| [`sqlair-placeholder-style`](../upstream/sqlair-placeholder-style/status.md) | `7bbea3b5-54ae-4766-8d29-6c2f341eda69` (authorized takeover from `6e9894b2`, 2026-11-14) |
| [`4.0-machine-provisioner-retry`](../upstream/4.0-machine-provisioner-retry/status.md) | `7d23d956-96b9-4830-9089-2e51488b8f88` (user-directed breakout, 2026-12-08) |
| [`4.1-dummy-load-charm`](../upstream/4.1-dummy-load-charm/status.md) | `fb3f3783-02df-4eda-b407-59f007c5366c` (user-directed breakout, 2026-12-15) |
| [`dqlite-follower-apply`](../upstream/dqlite-follower-apply/status.md) | `9140050b-3426-4935-a09a-547bdd82a72e` (user-directed canonical/dqlite breakout, 2026-12-18) |

Absence from this table does not establish that an existing branch is
unowned. Historical records may omit assignments; confirm before takeover.

### Historical operation query review update (2026-11-17 22:10 UTC)

[#23693](https://github.com/juju/juju/pull/23693) is open at `9b2e784d3c`.
Simon requested direct queries instead of the dynamic size-query builder.
The published follow-up uses static aggregates, constant row-size estimates
and measured variable text. It retains the NULL fix and object-store content
accounting; estimates can change pruning decisions near the limit. The PR
description and reply to Simon were published, but the thread remains open.
Review is required. Current Actions checks pass except for a cancelled macOS
client test and skipped jobs; local SQLite, real-dqlite, scoped lint and
txncheck passed. Manual controller QA and full pre-check remain unrun.

An optional PostgreSQL 16.15 diagnostic ran adapted SQL against isolated
operation and object-store tables: the estimate and 32 boolean-filter
combinations passed, and the original non-text `octet_length` issue was
reproduced. The branch's SQLite-only `IN uuids` syntax failed; the explicit
subquery already merged in #23750 passed, and a merge preview retained it.
This is not full Juju/Sqlair PostgreSQL acceptance. The temporary schema was
rolled back. PoC reconciliation remains separate.

## Branch summaries

The coordinator refreshes this snapshot at handoff, landing or a status
sweep. Workers update their branch record, not this dashboard on each
commit or review. GitHub is authoritative for live PR state. A merged PR
does not establish functional QA or PoC integration.

### GitHub and coordination snapshot (2026-12-17 19:36 UTC)

The targeting decision above was made after this snapshot and supersedes
its proposed next actions for schema-changing 4.1 branches.

Twelve user-owned PRs remain open: ten Juju and two SQLair. None is
established as merge-ready; nine have review, design, conflict or QA work
to advance, and three await review or a prerequisite. Heads were rechecked
after review and CI inspection. Skipped checks are not passes.

- #23885 merged on 2026-12-15 at head `66aef8c256` as `0ce1fd39c3`.
  This is a test-only synchronization fix; its owner-held record remains
  unchanged and its reservation is retained. At the user's request, its
  clean worktree and merged local and origin branches were removed on
  2026-12-17.
- #24054 has seven unanswered human checker comments from December 15:
  four requests and three suggestions. It now conflicts with `main`.
  Van Cleef's earlier suggestions were answered. Its LXD charm deployment
  and aggregate jobs failed; the deployment log returned 404. Functional
  controller QA and human review remain.
- #23907 conflicts with `main`; evaluate Van Cleef's eight December 4
  suggestions against the agreed combined 4.2 scope. Its arm64 bootstrap,
  LXD and MicroK8s smoke and aggregate checks failed, and migration was
  canceled. Real-dqlite validation and schema comparison remain.
- #23723, #23724 and #23838 conflict with 4.1; coordinate their owners
  before resolving conflicts. #23724's migration QA and #23838's
  fresh-install QA predate their current heads. #23806 and #23807 still
  need live QA; #23766 retains its sharing, supported recovery,
  reattachment and storage/migration QA hold.
- #23688 is mergeable but still requires human review. Draft #24053 needs
  a pilot scope decision. SQLair #195's failed spelling check still depends
  on #194; rerun against the updated base after #194 lands.
- The external `usertimeupdater` #24140 review response was published on
  December 15; its owner-held record still describes the response as a
  draft. It is not a user-owned PR or a new response assignment.

No branch records, reservations or PoC integration state were changed.

### Historical GitHub and coordination snapshot (2026-12-12 19:25 UTC)

Thirteen user-owned PRs remain open: eleven Juju and two SQLair. None is
established as merge-ready; ten have review, CI, QA, design or conflict
work to advance and three await review or a prerequisite. Heads were rechecked
after review inspection. The host clock advanced inconsistently during the
sweep; the timestamp identifies its initial GitHub observation.

- #23784 merged on 2026-12-11 at head `a18cbce1ef` as `463510a07e`;
  compare its certificate-preserving implementation with the PoC. The
  multi-certificate live QA predates the final head; automated end-to-end
  coverage remains separate. Its owner-held record remains unchanged.
- #24051 closed without merging on 2026-12-11 in favor of #24054. The 4.1
  owner-held record still describes it as open; retain its reservation.
- #23766's recovery question received a tentative answer on December 11;
  reviewer confirmation and a supported, validated recovery path remain.
  Preserve the sharing, reattachment and storage/migration QA merge hold.
- #23838 implements and answers Simon's Go-tool request at `8aae69f20c`.
  Executed checks, including static analysis and Read the Docs, pass;
  earlier QA predates this head. Repeat fresh-install QA and await human
  re-review.
- #23907 conflicts with `main`. Evaluate Van Cleef's eight December 4
  suggestions against the combined 4.2 decision, coordinate conflict
  resolution, and repeat dqlite validation and schema comparison. Its arm64
  bootstrap, LXD/MicroK8s smoke and aggregate checks fail; migration was
  canceled. No common cause is established.
- #24054 is mergeable at `161647626a`; its bot feedback was answered.
  The current LXD charm deployment and aggregate checks failed. The failed
  job's log was unavailable; functional controller QA and human review
  remain. Do not infer the cause or PostgreSQL acceptance.
- #23688 and #23723 conflict with 4.1; coordinate with their owners.
  #23724 needs current-head migration QA and the later exposure/lookup
  combined guard. #23806 and #23807 retain live QA obligations. #23885
  has human approval and reported QA, but GitHub still requires review.
- #24053 remains an experimental draft. SQLair #195's spelling check
  still depends on #194; rerun it against the updated base after #194 lands.
  Neither landing nor a PoC implementation establishes integration.

### Historical GitHub and coordination snapshot (2026-12-10 22:10 UTC)

Fifteen user-owned PRs remain open: thirteen Juju and two SQLair. None
is established as merge-ready: twelve have review, CI, QA, conflict or
draft work to advance, and three await review or a prerequisite. No new
landing was found. Review and CI were inspected on the recorded heads;
the host clock advanced inconsistently during the sweep, so the timestamp
marks the initial GitHub snapshot rather than a reliable completion time.

- #23766 has pedramktb's unanswered December 8 recovery question. Preserve
  the sharing, supported recovery, reattachment and storage/migration QA
  merge hold. #23838 has Simon's unanswered Go tool stanza request and a
  failed Read the Docs status of unconfirmed cause.
- #23784 has two unanswered December 10 `slices.Sort` comments despite
  human approvals. Its multi-certificate QA predates the current head.
- #24051 conflicts with 4.1 and has one unanswered Van Cleef issue and
  one suggestion. #23907 has eight older-head suggestions to evaluate,
  plus real-dqlite validation and schema comparison. Both need human review.
- #24054 conflicts with main; its bot feedback was answered. Its export
  sync check requests the 4.0.18 payload update; arm64 bootstrap, migration,
  smoke and aggregate checks also failed or were canceled. #23907 has
  similar arm64, migration and smoke failures. Both arm64 logs show API
  connection refusals, not a confirmed common cause.
- #23688 and #23723 conflict with 4.1; coordinate with owners before
  changing them. #23724 is approved and was mergeable with passing executed
  checks, including the previously failed arm64 and aggregate jobs. Its
  recorded migration QA predates its current head; confirm current-head QA.
  Preserve the exposure/lookup combined-guard obligation.
- #23806 and #23807 have approvals and passing executed checks but still
  need live QA. #23885 has a human approval and reported QA, but GitHub
  still requires review. #24053 remains an experimental draft.
- SQLair #195 still depends on #194 for its failed spelling check; rerun
  against the updated base after #194 lands. Neither upstream landing nor
  a PoC implementation establishes integration. Reservations and
  owner-held records remain unchanged.

### Historical GitHub and coordination snapshot (2026-12-09 19:02 UTC)

Fifteen user-owned PRs remain open: thirteen Juju and two SQLair. Five
previously open or newly published PRs landed: #23751, #23759, #23884,
#24052 and #24084. Merge heads, commits and remaining obligations are in
[UPSTREAM-DONE.md](../UPSTREAM-DONE.md). The owner-held branch records retain
their older open snapshots; reservations remain in place.

- #23766 has an unanswered human upgrade-recovery question and remains on
  hold for sharing compatibility, supported recovery, reattachment and
  storage/migration QA. #23838 has a human request to use Go tool
  dependencies and a failed Read the Docs status of unconfirmed cause.
- #24051 conflicts with 4.1 and has one unanswered Van Cleef issue and
  one suggestion. #23907 has eight older-head suggestions to evaluate,
  and needs real-dqlite validation and functional schema comparison.
  #24054's four suggestions were answered on its updated head; export
  version synchronization and arm64, migration and smoke CI need attention.
- #23688 and #23723 conflict with 4.1; coordinate with owners before
  changing them. #23724 is mergeable with two approvals, but its arm64
  snap build and aggregate failed. Preserve the exposure/lookup combined
  guard obligation. #23784's multi-certificate QA predates its current
  head; #23806 and #23807 still need live QA.
- #24053 remains an experimental draft. SQLair #195 still depends on
  #194 for its failed spelling check; rerun after #194 lands. Neither
  upstream landing nor a PoC implementation establishes integration.

### Historical GitHub and coordination snapshot (2026-12-07 15:55 UTC)

Nineteen user-owned PRs remain open: seventeen Juju and two SQLair.
None is merge-ready. No new landing was found among the previously open
tasks. Active owners' records and concurrent planning edits were preserved.

- [#23907](https://github.com/juju/juju/pull/23907) was rebased onto
  `main` and is mergeable at `4bdc264081`; the older conflict snapshot
  below is superseded. Its older-head Van Cleef review has eight
  suggestions to evaluate against the combined 4.2 scope and current head.
  Real-dqlite validation, functional schema comparison and human review
  remain. Its Actions arm64 bootstrap, LXD and MicroK8s smoke, migration
  and aggregate jobs did not pass.
- [#24051](https://github.com/juju/juju/pull/24051),
  [#24052](https://github.com/juju/juju/pull/24052) and
  [#24054](https://github.com/juju/juju/pull/24054) have new, unanswered
  Van Cleef reviews. Evaluate their claims and suggestions, not as
  established defects. #24051 remains coordinated with
  [canonical/sqlair#195](https://github.com/canonical/sqlair/pull/195);
  #24052 is the separate lifecycle-test rewrite. #24054's static analysis
  reports a package comment outside `doc.go`; its arm64 bootstrap, LXD and
  MicroK8s smoke, migration and aggregate jobs also did not pass.
  Both main-target PRs' arm64 logs show controller API connection refusals;
  this does not establish a common cause for their failures.
- [#24053](https://github.com/juju/juju/pull/24053) is an experimental
  draft overlapping #24051, not an ordinary review-ready PR. Decide its
  pilot scope and test additions before expanding it.
- #23688, #23723 and #23724 conflict with 4.1. Coordinate with owners
  before changing them; retain exposure's combined guard obligation with
  lookup keys. #23766 remains on hold for sharing compatibility,
  supported source recovery, reattachment and storage/migration QA.
  #23784's multi-certificate QA predates its current head.
- #23838's Read the Docs status remains failed, with unconfirmed cause.
  SQLair #195's spelling check remains failed and depends on #194; rerun
  against the updated base after the prerequisite lands.
- The PostgreSQL test harness is now claimed as
  [`4.2-postgresql-tests`](../upstream/4.2-postgresql-tests/status.md);
  H3b, full-schema acceptance, H4 and CI remain incomplete. Coordinate
  existing CI/integration reservations rather than transferring them by
  implication. The PoC's local 4.1 work is not final integration evidence.

### Historical coordination decisions (2026-12-03)

For each confirmed move to 4.2, coordinate with the branch owner, rebase
the branch onto current upstream `main`, and set the PR's base to `main`.
Review the resulting diff and rerun the applicable CI and functional QA
on the rebased head. Changing the PR base alone does not rebase the branch.

- Review and land schema ordering and the move to `domain/schema/dqlite/`
  together on 4.2 (`main`), using the
  [layout branch](../upstream/4.1-schema-layout/status.md). The user will
  retarget and update [#23907](https://github.com/juju/juju/pull/23907)
  and close standalone [#23890](https://github.com/juju/juju/pull/23890)
  without merging it. At this check both still target `4.1`, #23907 is
  still a draft, and #23890 is still open. The old PR descriptions and
  branch records retain the superseded two-PR landing sequence.
- Ordering still owns the deliberate patch-order and hash changes. The
  directory move must preserve the ordered patch bytes and hash inputs.
  Keep SQL semantic changes and PostgreSQL infrastructure out of the
  combined PR. Recheck the target base, schema compatibility and final
  combined head before acceptance.
- The Mattermost review note also proposed 4.2 for application exposure
  [#23723](https://github.com/juju/juju/pull/23723) and filesystem
  attachments [#23766](https://github.com/juju/juju/pull/23766). At that
  observation both targeted `4.1`. Preserve exposure's combined-guard follow-up and the
  filesystem attachment merge hold; a retarget would not resolve either.
  The 2026-12-17 targeting decision above supersedes this proposal.
- [#23755](https://github.com/juju/juju/pull/23755) closed without merging:
  the team decided not to make the PR-guidance changes at this time.
  [#23759](https://github.com/juju/juju/pull/23759) is now CI-only at
  `94a4cd4261`: dqlite 1.18.8 preserves NULL Booleans, so the logging and
  machine state packages can rejoin the real-dqlite domain sweep.
  Simon's approval predates the rewrite.

### Schema proposal update (2026-12-04 15:16 UTC)

Standalone [#23890](https://github.com/juju/juju/pull/23890) closed
without merging at 15:06 UTC in favor of the combined proposal.
[#23907](https://github.com/juju/juju/pull/23907) now targets `main` and
is no longer a draft. Its head remains `9c8f98cd16` and GitHub reports
conflicts and review required. Coordinate with the owner to rebase onto
current `main`, review the diff, and rerun applicable CI and functional
QA. Retargeting alone did not rebase or validate the branch. Owner-held
records retain their earlier state and were not changed.

### Historical GitHub and coordination snapshot (2026-12-04 13:41 UTC)

Sixteen queued PRs remain open: fourteen Juju and two SQLair. None is
merge-ready. [#23764](https://github.com/juju/juju/pull/23764) merged on
2026-12-04 at head `07213864fc7cca77bf3d749571921346d4dd8725`, merge
`4560a88a2ed5d5f0c652e84a0b2ca84bbcb83101`. It retries migration-job
snap installation; a live migration and Snap Store retry were not
validated locally. Its owner-held
[record](../upstream/4.1-migration-snap-retry/status.md) still describes the
open PR and was not changed.

- #23688, #23723 and #23724 conflict with 4.1; coordinate with their
  owners before resolving conflicts. #23724's `Checks` dependency install
  failed fetching an arm64 dqlite package with HTTP 503. Reconcile the
  exposure/lookup guard when both changes meet.
- #23907 remains a draft on 4.1; the combined ordering/layout proposal
  needs the planned coordinated rebase and retarget to main. #23890
  remains open and superseded, with multiple failures, including export
  version synchronization and upgrade pre-check. Prepare its closure
  separately; neither publication nor closure is authorized by this sweep.
- #23766 retains its attachment-invariant, recovery and QA merge hold.
  #23784's successful multi-certificate QA predates its current merged
  head; automated coverage is a separate follow-up.
- #23759's rewritten CI-only head passed its executed unit and aggregate
  checks; other jobs were skipped. Simon's approval predates the rewrite,
  and the requested review remains outstanding.
- #23838's Read the Docs status remains failed, with unconfirmed cause.
  SQLair #195's spelling failure remains dependent on #194; rerun after
  the prerequisite lands. Neither SQLair PR has landed.

The active owners' records and reservations were preserved. The PoC's
local 4.1 refresh is not final integration or acceptance evidence.

### Historical GitHub and coordination snapshot (2026-12-03 16:12 UTC)

All 18 queued PRs remain open; none is merge-ready. No new landing or PoC
integration was established. GitHub heads were rechecked after review and
CI inspection. Human review, CI, functional QA and reconciliation remain
separate gates.

- #23688 and #23724 now conflict with 4.1; #23723 remains conflicting.
  Coordinate with their owners before resolving conflicts. The combined
  exposure/lookup guard remains a separate integration obligation.
- #23890 is at `dd589e82bfa236a8443cde1513451852e3cc3229`, conflicts
  with 4.1 and has multiple failed checks. Its export-version sync check
  reports a 4.0.17 update is needed; investigate against the current base.
  CLA returned HTTP 503; JAAS, migration and the arm64 snap build reported
  Snap Store failures. Upgrade pre-check, MicroK8s and other smoke jobs
  also failed. The aggregate failed; it was not just a macOS cancellation.
  The owner-held record predates this head. Land ordering before reconciling
  draft #23907.
- #23764 is at `07213864fc`: the two Van Cleef suggestions were implemented
  and answered. Simon and anvial approved; the user's review is requested.
  CLA returned HTTP 503, JAAS could not contact the Snap Store and migration
  failed in LXD setup fetching snap assertions. Read the Docs also failed.
  No Jenkins status is reported on this head; no Jenkins logs were accessed.
- #23766 retains its attachment-invariant and source-repair merge hold.
  #23759's casts and sentinel still require coordinated dqlite 1.18.8
  verification and a keep/remove decision. #23784 has reported successful
  multi-certificate manual QA; automated CI coverage is a separate follow-up.
- #23838's Read the Docs status remains failed. SQLair #195's spelling
  failure remains dependent on #194; rerun after #194 lands. Neither SQLair
  PR has newly landed.

The active owners' records and reservations were preserved. The PoC's
local 4.1 refresh is not final integration or acceptance evidence.

### Historical GitHub and coordination snapshot (2026-12-01 14:03 UTC)

All 18 queued PRs remain open; none is merge-ready. No new landing or PoC
integration was established. GitHub heads were rechecked. The #23764
Copilot PR is no longer a draft and has two human approvals, but its
Jenkins merge job failed. Van Cleef's November 30 review has two unanswered
optional suggestions. The user's review is still requested.

- #23890 has a new head `ce5356c81fa143a2d1c2396d59fe1708cf561dde`
  containing a November 30 merge of upstream 4.1. GitHub nevertheless
  reports a conflict. Coordinate with its owner before resolving it; the
  owner-held record still describes `b622931495`. Layout #23907 remains
  a draft behind ordering and must not be reconciled before it lands.
- #23723 remains conflicting after charm landed. #23724 and #23784 are
  reported mergeable, and #23784's Jenkins check now succeeds. This does
  not satisfy their outstanding review, coverage or combined-guard gates.
  #23784's head `45b1ae15b667ffd531936d153b97b0647b3a5504` also includes
  a November 30 merge of upstream 4.1; its owner record predates that head.
- #23766 retains its attachment-invariant and source-repair merge hold.
  #23759's casts and sentinel still require coordinated dqlite 1.18.8
  verification and a keep/remove decision.
- #23838's Read the Docs status remains failed. SQLair #195's spelling
  check remains failed and depends on #194; rerun after #194 lands.
  The cause of #23764's Jenkins merge failure is unverified; Jenkins logs
  were not accessed.

The active owners' records and reservations were preserved. The PoC's
local 4.1 refresh is not final integration or acceptance evidence.

### Historical GitHub and coordination snapshot (2026-11-30 16:54 UTC)

Eighteen user-queued PRs remain open: sixteen Juju, including the assigned
Copilot draft, and two SQLair. None is merge-ready. Eleven have work to
advance and seven await review or a prerequisite; review, CI, QA and PoC
reconciliation are separate gates. The external #23908 is context, not
another queued PR.

- Charm #23710 merged on 2026-11-27 as
  `f5da06da5d35da70c589b4211daca62148763807`, final head
  `838abf41ea3645d211f566de6d85cf8c640a3908`. Coordinate ownership before
  reconciling and regenerating exposure #23723; retain its combined-guard
  coordination with #23724. Compare the charm cherry-pick with the landing.
- U21 #23769 merged on 2026-11-30 as
  `e101c644364a9eabdff3699eb8db344c8d79f9b3`, final head
  `d41e793fe4612c5e6eb94151ffe943ca3835d019`. Its integer schema and
  legacy import correction must replace the PoC text workaround through
  the owned integration process; assess mainline propagation separately.
- #23723, #23724, #23784 and #23890 conflict with 4.1. Coordinate their
  owners before resolving conflicts. Layout draft #23907 follows #23890
  and must not be reconciled before the ordering prerequisite lands.
- #23766 retains its attachment-invariant and source-repair merge hold.
  #23784's Jenkins check and #23838's Read the Docs status fail; their
  causes are unconfirmed. Jenkins logs were not accessed.
- #23759's nullable-Boolean casts and sentinel need coordinated 1.18.8
  verification before a keep/remove decision. The claimed keymanager
  `RETURNING` follow-up is blocked by a SQLite SQLair row-iteration error;
  retain its insert/lookup workaround.

The #23710 owner-held record is dirty and the #23769 record remains owned;
neither was changed. The in-progress PoC rebase is not integration evidence.

### Historical GitHub and coordination snapshot (2026-11-25 19:29 UTC)

Twenty queued PRs remain open: eighteen Juju, including the assigned
Copilot draft, and two SQLair. None is merge-ready. Human QA feedback on
#23710 needs a response and corrections to the proposed steps; its Jenkins
merge status fails. #23784 has no human review: the previous snapshot's
unanswered-human-review statement was incorrect. Its bot feedback was
answered, but its Jenkins check fails and GitHub reports conflicts.

- #23693 merged on 2026-11-24 as
  `214c2d2f9876a18891c64b062f6c7a261bb1f0cc`, final head
  `9b2e784d3c01bf5151f141767f52840646af80da`. Compare the final static
  estimator, NULL behavior and object-store accounting with the PoC;
  reconciliation has not been verified.
- #23805 merged on 2026-11-23 as
  `286d49b4cf43e543f03b6d1ab4af6c0b27d67b08`, final head
  `78739d283b8d27eb14f4738ce499395dd54c705b`. Compare the landed ingress
  and egress lexical-order contracts with the PoC before reconciliation.
  The ordering-contract question was not explicitly answered in review.
- The #23766 attachment-invariant and source-repair merge hold remains;
  its previously failed Jenkins status has recovered. #23838's Read the
  Docs status fails; its current GitHub Actions checks no longer fail.
  Jenkins logs were not inspected.
- #23890 conflicts with current 4.1. Resolve its ordering changes in
  coordination with the owner before landing; draft #23907 also conflicts
  and remains behind it. Do not reconcile the draft before its parent lands.
  #23723 remains behind #23710 and must reconcile its combined guard with
  #23724 when the changes meet.
- #23884's Read the Docs status has recovered. SQLair #195 still has a
  spelling failure dependent on #194; rerun after #194 lands.

The branch records for the two newly merged PRs still show open snapshots;
their owner-held records and reservations were not changed. The dirty
PostgreSQL test-infrastructure record was also preserved.

### Historical GitHub and coordination snapshot (2026-11-20 20:43 UTC)

Twenty-one queued PRs remain open: nineteen Juju, including the assigned
Copilot draft, and two SQLair. None is merge-ready; five have work the user
can advance and sixteen await others or prerequisites. Review, CI, functional
QA and PoC reconciliation remain separate gates.

- #23683 merged on 2026-11-19 as
  `59dcd6d951814fa098a11ca3be103314bb6894e8`, final head
  `f50dfe4257d1627711ab6f65ce013b4504f3af5c`. Compare its U7 view and
  import changes with the PoC equivalent before claiming reconciliation.
  The owner-uncertain branch record still shows the pre-merge state.
- #23766 remains on explicit merge hold pending the attachment invariant
  and source-repair decision. This is the user's semantic decision, before
  migration/storage QA.
- #23805 has human approvals and reported manual QA, but current Jenkins
  check and merge jobs fail and its ordering-contract question needs a
  direct user decision.
- #23784 has an unanswered human review and its Jenkins check fails;
  investigate Jenkins rather than assuming another review action.
- #23838 has its Read the Docs build failing and review remains. Bot
  findings were answered; functional QA was reported passed.
- #23807 has Simon's approval and no live GitHub Actions failure, but the
  review gate, Kubernetes/live QA and CI remain incomplete. #23759 was
  rebased onto current 4.1 at 017254fb36c1 and awaits CI/re-review.
- #23890 is at `b622931495`: Van Cleef's SQL issue and single-connection
  suggestion were addressed and answered; SQL CI and reported live schema
  comparison passed. Human review remains; Jenkins succeeded after an
  earlier pending observation.
  Draft #23907 is at `9c8f98cd16`, stacked on #23890 for comparison.
  Land ordering first, then reconcile the layout branch with the landed
  base; skipped draft checks are not passes.
- #23885's bot suggestions were answered; human review remains. Its Read
  the Docs status has recovered. #23884's lease-expiry suggestion was
  answered and deferred to separate work; human review and a failed Read
  the Docs status remain. Preserve its active owner's record.
- #23838's documentation and aggregate Actions checks and Read the Docs
  status fail. #23766 remains on hold pending its attachment invariant
  and repair decision; Jenkins fails. #23805 has approvals and reported
  QA but failed Jenkins statuses and an unanswered ordering-contract
  question. Jenkins and Read the Docs logs were not inspected.
- SQLair [#195](https://github.com/canonical/sqlair/pull/195) has two
  current-head approvals; its failed spelling check depends on
  [#194](https://github.com/canonical/sqlair/pull/194). Rerun after the
  prerequisite lands.

### Historical GitHub and coordination snapshot (2026-11-19 13:31 UTC)

Twenty-two queued PRs remain open: twenty Juju, including the assigned
Copilot draft, and two SQLair. One is ready for explicit merge authorization,
thirteen need user action, and eight wait on others or a prerequisite.
Review, CI, functional QA and PoC reconciliation remain separate gates.

- #23683 has Simon's and tugudd's approval on `f50dfe4257`; tugudd
  reported QA passed. Required checks pass, and GitHub reports mergeable
  and clean. Tugudd also noted related earlier #23090; the current PR
  describes the remaining bulk-import and view-guard scope. Merge requires
  explicit authorization, and beta schema compatibility remains relevant.
- #23890, #23885 and #23884 were published after the previous snapshot.
  Van Cleef's new feedback needs evaluation: #23890 has one issue and
  one suggestion; #23885 has two suggestions; #23884 has one suggestion
  concerning a separate production lease-expiry question. #23890's SQL
  lint job failed; #23885 and #23884 have failed Read the Docs statuses.
- #23838 is at `57e2ea08c3`; the review feedback was answered and the
  user reported the documented manual QA passed. Its documentation build
  and aggregate failed, as did Read the Docs. The owner recorded a drawsvg
  import failure in an earlier documentation attempt; the cause of the
  separate Read the Docs failure is unconfirmed.
- #23764 remains a draft with the user's review requested; the user
  commented on the retry workaround. #23766 retains its attachment-invariant
  merge hold and failed Jenkins status. #23805 has current-head approval
  and reported QA but failed Jenkins statuses. Jenkins logs and Read the
  Docs failures were not investigated.
- SQLair [#195](https://github.com/canonical/sqlair/pull/195) has two
  current-head approvals; its spelling check still fails and depends on
  [#194](https://github.com/canonical/sqlair/pull/194). Do not treat
  either the approvals or the prerequisite's checks as a pass on #195.

The active owners' records and existing local planning changes were
preserved. The dirty PoC plan was not updated by this sweep.

### Historical GitHub and coordination snapshot (2026-11-18 13:34 UTC)

Nineteen queued PRs remain open: seventeen Juju, including the assigned
Copilot draft, and two SQLair. Heads were rechecked. Review, CI, functional
QA and PoC reconciliation remain separate gates.

- #23731 merged on 2026-11-18 at head
  `e63bb20830acd2059ec335e29d4be069d950d748`, merge
  `31e6c07744f9678b705a85b966210f79d6e92dd7`. Compare the landed sequence
  allocator with the Stage 5 PoC implementation before reconciliation.
  The owner-held branch record still describes the pre-merge state.
- #23838 has one unanswered Van Cleef issue and four suggestions; the
  Go 1.27 behavior recorded by the owner is relevant to evaluating the
  issue. Human review and fresh-install QA remain.
- #23766 remains on hold pending the attachment-invariant and source-repair
  decision; Jenkins fails. #23805 also has failed Jenkins statuses.
  Jenkins logs were not investigated. #23759 has failed static analysis;
  #23806 and #23807 have failed Actions jobs. Do not infer a shared cause.
- #23723 remains behind #23710 and must reconcile its combined guard with
  #23724 when the changes meet. SQLair #195's spelling check remains
  dependent on #194. The assigned Copilot draft #23764 awaits user review;
  its reported CI is insufficient to establish required validation.

### Historical GitHub and coordination snapshot (2026-11-17 22:45 UTC)

The 19 planned Juju and SQLair PRs remain open, as does the separately
assigned Copilot draft #23764. No new landing was found.

- #23731: pedramktb approved head `696c116f79`, reported QA passed and
  recommended merging 4.1 into the PR. Evaluate and respond to that
  recommendation before considering a merge; prior bot feedback was answered.
- #23755: head `226d85ae23` moves the guidance to `AGENTS.md`, deletes the
  old file and updates links. The author replied to the reviewers; await
  human re-review. Current checks have completed successfully or were skipped.
  Its owner-held planning record has local changes and was not edited here.
- #23693: head `9b2e784d3c` implements Simon's direct-query request and
  has a published reply; await his confirmation. The Actions aggregate
  passes, though the macOS client job was canceled. Manual QA remains.
- #23838: the previously failing arm64, migration and LXD jobs and the
  Actions aggregate now pass on the same head; some jobs were skipped.
  Human review, fresh-install QA and evaluation of Van Cleef's one issue
  and four suggestions remain.
- #23805 and #23766 still have failed Jenkins statuses; #23766 remains on
  hold. #23723 remains behind #23710 and must reconcile its combined guard
  with #23724 when the changes meet. SQLair #195's spelling check remains
  dependent on #194.

Existing local changes and owner-held records were preserved. Jenkins logs
were not investigated.

### Historical GitHub and coordination snapshot (2026-11-17 14:08 UTC)

Seventeen planned Juju PRs and two SQLair PRs remain open; no new
landings were found. GitHub also shows a separate bot-authored Juju draft
assigned to the user with a review requested. Heads were rechecked.
Review, CI, functional QA and PoC reconciliation remain separate gates.

- #23693: Simon asks whether the dynamically assembled size queries should
  be replaced with direct queries. Evaluate and respond; preserve the
  reviewed NULL-as-zero behavior. An earlier human approval remains.
- #23755: anvial asks to put the guidance in `AGENTS.md` and delete the
  old file. Evaluate that request and Simon's earlier discussion before
  preparing a response or patch. Both branch records have unestablished
  ownership and retain their earlier snapshots.
- #23838: Van Cleef's November 17 review reports one issue and four
  suggestions. Evaluate the claim about unset `GOBIN` against the owner's
  recorded Go 1.27 observations; the three Codex findings were answered.
  Human review, fresh-install QA and failed arm64, migration and LXD
  smoke checks remain.
- #23805: manadart approved the current head; Simon commented `/merge`.
  The Actions aggregate now passes, but both Jenkins statuses fail.
  The owner reports two-controller QA passed. The prior ordering-contract
  question was not explicitly answered; bot feedback was addressed.
- #23769: Simon approved the current head; GitHub still requires review.
  #23766 retains its attachment-invariant merge hold. #23723 remains
  behind #23710; reconcile its combined guard with #23724 when they meet.
  SQLair #195's spelling check remains dependent on #194.
- #23764, `copilot/fix-github-actions-migrate-job`, is a separate
  bot-authored draft not listed in the branch records. The user is assigned
  and requested as reviewer; Simon and anvial approved its current head.
  Only a documentation status is reported, so required CI is not established.

GitHub job metadata identified failed steps; requested Actions log output
was empty in this sweep. Jenkins logs were not investigated. The active
owners' records and existing local planning changes were not overwritten.

### Historical GitHub and coordination snapshot (2026-11-16 20:06 UTC)

Seventeen Juju PRs and two SQLair PRs remain open. The following updates
supersede the preceding snapshot; CI is still running on #23838. GitHub
review and CI status do not establish functional QA or PoC integration.

- #23809 merged at `039998905e18a9d414e2a36e13128eb0aaad7a02` on
  2026-11-16, merge `13e2e9c7a358385b3e49c878ff873fc58ad7e116`. Compare
  its final SQL with the PoC before reconciliation. Its owner-held branch
  record still shows the earlier open state and was not changed.
- #23805 is at `62a12cdc6a`; the owner reports two-controller manual QA
  passed. The ingress and egress follow-up and reply address Van Cleef's
  suggestions. Simon approved an earlier head; the review gate remains.
  Current static analysis and unit tests pass; JAAS, arm64, migration and
  smoke jobs failed, and Jenkins failed. Logs show archive and snap-store
  connection failures in several jobs; do not infer a single cause.
- #23838 is at `5c6eb270e6`; all three Codex claims have published replies.
  Human review remains. Current arm64, migration and several LXD smoke jobs
  failed; another smoke job was still running. Logs include snap-store
  timeouts and controller connection failures, without a confirmed common
  cause. The earlier canceled documentation check passed on this head.
- #23766 retains its attachment-invariant merge hold and failed Jenkins
  status. #23723 remains behind #23710; reconcile its combined guard with
  #23724 when the changes meet. SQLair #195's spelling CI remains dependent
  on the fix in canonical/sqlair#194, not a new spelling investigation.

### Historical GitHub and coordination snapshot (2026-11-16 15:18 UTC)

Of the 20 previously queued Juju PRs, 18 remain open. Two additional
user-owned sqlair PRs are open. None is merge-ready: review gates,
functional QA, CI, or a merge hold remain. GitHub heads were rechecked.
Skipped checks are not passes.

- #23765 merged 2026-11-14 at head `3b733c237bc98f8669307dae42091469c579542d`,
  merge `d0876dfe9ad11a760223252f45f0f0fc3c174457`. Preserve NULL
  Boolean/timestamp fidelity and revisit the markers with the dqlite fix.
- #23729 merged 2026-11-16 at head `c55d5839e5516157d5017b66ece7655861f2b61e`,
  merge `f9ddbaee6b90b8d67f84535b67f7fb2b32d5d0f5`. Compare its lease-pin
  conflict handling with the PoC implementation; reconciliation is pending.
  The owners of both branch records are not established, so their stale
  current sections were not edited.
- #23838 is at `0ed7ee32e4`; its two earlier Codex claims were answered,
  but a new claim about spaces in the first GOPATH entry is unanswered.
  Documentation generation was canceled and the aggregate failed; human
  review and functional QA remain.
- #23805 has a new Van Cleef comment with three optional suggestions.
  Static analysis reports GO-2026-6859; JAAS, arm64, migration, upgrade and
  smoke jobs also failed. #23759 reports the same vulnerability ID; #23806
  has an LXD setup failure; #23807 has JAAS, arm64, migration and MicroK8s
  failures. These observations do not establish a common cause.
- #23809 has two human approvals and passing required checks; functional QA
  remains. #23766 retains its attachment-invariant merge hold and failed
  Jenkins status. #23723 remains behind #23710; reconcile its combined
  schema guard with #23724 when the changes meet.
- The PostgreSQL test owner records H2 complete and approved independent
  H3b work in progress. Full-schema acceptance remains blocked on shared
  fixes; H3c, CI and combined integration are not complete.
- SQLair `agent-guidance` [canonical/sqlair#194](https://github.com/canonical/sqlair/pull/194)
  has passing checks but no human review. `numbered-placeholders`
  [canonical/sqlair#195](https://github.com/canonical/sqlair/pull/195)
  has no human review and a spelling failure for existing `security.md`
  words. #194 fixes that failure and its spelling check passes. Both PRs
  remained open when rechecked on 2026-11-16. After #194 lands, rerun
  #195's spelling check against the updated base; do not assume it passed
  from #194's result. The configurable alternative is a published branch,
  not another PR.

### Historical GitHub and coordination snapshot (2026-11-14 19:03 UTC)

All 20 queued Juju PRs remain open. #23765 satisfies the recorded review,
required CI and QA gates; merging still requires explicit authorization.
No new landing or PoC reconciliation was verified in this sweep.

- #23769 is at `d41e793fe4`, not the head in its branch record. Simon
  approved an earlier head; required checks pass at the new head, but
  GitHub still requires review. Its integer-schema correction and later
  mainline/PoC reconciliation remain distinct from the PoC text workaround.
- #23751's required checks pass; human review and functional QA remain.
  #23759's static analysis and #23805's static analysis report
  GO-2026-6859. #23805 also has multiple setup/smoke failures.
- #23806 has an LXD setup failure; #23807 has failed JAAS, arm64 snap,
  migration and MicroK8s jobs. #23809's bundle smoke was canceled and its
  aggregate failed. These are separate observations, not a common diagnosis.
  #23766 retains its merge hold and failed Jenkins status.
- #23838 has two unanswered Codex claims about incompatible preinstalled
  `golangci-lint` and `yq`; evaluate them, request review and perform
  functional QA. They are not confirmed defects.
- The PostgreSQL test owner reports H2 locally complete and H3a audited;
  full schemas remain blocked on shared source fixes. Decide whether the
  owner should continue independent generator-only work or pause. H3b/H3c,
  CI, full-suite enablement and integration are not complete.
- The claimed sqlair placeholder alternatives and their prerequisite have
  no PRs. Their owners record remaining real-dqlite validation, review
  drafts and documentation/decision work; keep their alternative designs
  and ownership separate. See their linked claim records.

### Transfer reconciliation and targeted GitHub check (2026-11-13 20:51 UTC)

Reconciled the pending local records with the transferred infrastructure
and installer updates. This is not a new sweep of all queued PRs. GitHub
confirmed the heads and states of juju/juju#23750, #23806, #23807, #23809
and #23838; validation and functional QA below remain attributed to their
original runs or author reports.

- X24 / #23750 is merged as `20a76d44fe97e2f9b5a1c5bcf01d9b2cf19d60d1`,
  final head `67daa565a6`. Its branch record now includes the merge and
  reported real-dqlite follow-up/manual QA. PoC reconciliation is pending;
  no code-branch ownership was assigned or changed.
- #23807 (`b2c4c91989`) and #23809 (`039998905e`) have Simon approvals,
  but GitHub still reports `REVIEW_REQUIRED` and aggregate checks `FAILURE`.
  Published responses are recorded; CI triage, the remaining review gate
  and functional QA are not complete.
- #23806 (`23034abf0e`) remains `REVIEW_REQUIRED` with aggregate checks
  `FAILURE`. The follow-up makes the controller lookup stream-free while
  retaining the model's target-stream check. True per-binary stream
  membership remains an unassigned design question, not implemented work.
- #23838 (`d8625d3f04`) remains `REVIEW_REQUIRED`; its aggregate checks
  report `SUCCESS`. Clean/repeated-install evidence and its limits are in
  the transferred record; the PR's functional QA remains to be performed.
  An aggregate status alone does not establish that every check ran.
- Schema layout and central test configuration are published fork
  checkpoints, not upstream landings or PostgreSQL execution. The reserved
  CI/integration branches still have no implementation beyond those
  checkpoints; follow their existing integration plan.

### Historical GitHub snapshot (2026-11-13 19:58 UTC)

Of 20 queued open PRs, #23765 is merge-ready subject to explicit user
authorization. Eleven have actionable QA, CI or design work; eight await
review or a prerequisite. GitHub heads were rechecked. Skipped checks are
not passes.

- #23838 was published during the sweep from the claimed developer-tooling
  branch. The transferred branch record now includes clean/repeated-install
  evidence and publication details. Review, CI and the PR's functional QA
  remain; the branch remains owner-held.
- #23750 merged on 2026-11-13 at head `67daa565a6`, merge commit
  `20a76d44fe97e2f9b5a1c5bcf01d9b2cf19d60d1`. The author reported
  real-dqlite follow-up validation and manual QA. Compare the earlier PoC
  X24 implementation with the landed result; reconciliation is not verified.
  Its branch record still says open and its owner is not established; it
  was not modified during this sweep.
- Simon's #23806 concern and Van Cleef's feedback were answered; await
  reviewer confirmation. #23807 and #23809 have fresh Simon approvals and
  answered bot feedback. All three still have failed CI and live QA pending.
- #23759, #23769 and #23805 retain failed CI. #23805's unit test logged a
  data race and static analysis reported GO-2026-6859; several other
  jobs failed during setup. Do not assume one cause for all failures.
- #23766 remains on hold pending the duplicate-attachment and source-repair
  decision; Jenkins failed. #23784 retains no-CA QA and multi-certificate
  integration coverage; #23731 and #23751 retain functional QA.
- #23723 remains behind #23710; regenerate after the parent lands. #23724
  and exposure still need their combined guard reconciled when they meet.

### Historical GitHub snapshot (2026-11-12 22:33 UTC)

All 20 queued PRs remain open. No merge is ready: review gates, CI,
functional QA or explicit holds remain. Heads were rechecked after the
review and CI inspection; branch records have not been taken over.

- Human review action: #23806 asks about the stream contract; #23807 asks
  to simplify an error path; #23809 asks to clarify or change the COUNT
  query. All three also have unanswered optional Van Cleef suggestions.
- #23766 remains on hold pending the duplicate-attachment and source-repair
  decision; its Jenkins check failed. #23750 has a failed merge Jenkins
  status and needs follow-up dqlite validation and QA.
- #23759, #23805 and #23807 have multiple failed CI jobs; #23769 has a
  failed default-bases smoke and aggregate; #23809 has failed static
  analysis. #23806's GitHub Actions workflows were queued and unavailable
  in the rollup. Failures are not evidence of a shared root cause.
- #23765, #23784, #23731 and #23751 retain recorded functional QA or
  coverage obligations. #23723 remains behind #23710; regenerate after
  the parent lands. #23724 and exposure still need the combined guard
  reconciled when they meet.
- Simon approved #23729 and explicitly deferred his broader error-helper
  suggestion to future work. #23755's guidance-location discussion was
  answered and awaits reviewer follow-up.

### Historical GitHub snapshot (2026-11-12 03:58 UTC)

20 queued open PRs; none is merge-ready. juju/juju#23750 has current-head
human approval but a failed Jenkins merge status. juju/juju#23766 retains
its explicit merge hold. CI failures also affect juju/juju#23759,
juju/juju#23769, juju/juju#23805 and juju/juju#23807. juju/juju#23809 was
published during the sweep; review and CI are pending. CI and review states
are snapshots, not acceptance or permission to merge. Jenkins logs were
not inspected. The branch records for juju/juju#23759 and juju/juju#23765
predate their current heads; coordinate with their owners rather than
overwriting them.

### Branch record summaries (mixed dated observations)

Open PR rows reflect the latest GitHub check and linked owner records;
landed and unclaimed task rows retain their recorded state.
The five landed-batch rows also record local PoC reconciliation on
2026-11-18; that is not a new upstream review or publication snapshot.

| Branch/task record | Recorded summary |
|---|---|
| [`4.1-agentbinary-conflict`](../upstream/4.1-agentbinary-conflict/status.md) | Landed upstream; retain recorded QA and PoC reconciliation limitations. |
| [`4.1-application-exposure-scope`](../upstream/4.1-application-exposure-scope/status.md) | Charm landed; coordinate ownership and reconcile/regenerate [#23723](https://github.com/juju/juju/pull/23723) for `main`, including the combined guard with #23724 when they meet. |
| [`4.1-binary-key-columns`](../upstream/4.1-binary-key-columns/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-blockcommand-order`](../upstream/4.1-blockcommand-order/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-boolean-and-aggregate-literals`](../upstream/4.1-boolean-and-aggregate-literals/status.md) | [#23809](https://github.com/juju/juju/pull/23809) landed; final SQL reconciled locally onto `d380e5e4fb` on 2026-11-18. The owner-held record still shows an open snapshot. |
| [`4.1-changestream-latest-row`](../upstream/4.1-changestream-latest-row/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-cmr-ingress-order`](../upstream/4.1-cmr-ingress-order/status.md) | [#23805](https://github.com/juju/juju/pull/23805) landed on 2026-11-23 at `78739d283b`; compare ingress/egress ordering with the PoC before reconciliation. Owner-held record remains stale. |
| [`4.1-controller-export-null`](../upstream/4.1-controller-export-null/status.md) | [#23765](https://github.com/juju/juju/pull/23765) landed; reconciled locally onto `d380e5e4fb`, including the quoted-user fixture follow-up. Revisit NULL markers when the dqlite dependency is fixed. The owner-uncertain branch record still shows an older open snapshot. |
| [`4.1-controller-node-id-text`](../upstream/4.1-controller-node-id-text/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-controllerupgrader-stream-result`](../upstream/4.1-controllerupgrader-stream-result/status.md) | [#23806](https://github.com/juju/juju/pull/23806): human approvals and GitHub approval gate satisfied; live QA remains. Current executed checks pass; skipped checks are not passes. Per-binary stream membership is separate design work. |
| [`4.1-crossmodel-secret-revisions`](../upstream/4.1-crossmodel-secret-revisions/status.md) | [#23688](https://github.com/juju/juju/pull/23688): coordinate ownership and the move to `main`; requested human review remains and bot feedback was answered. |
| [`4.1-cte-membership-subqueries`](../upstream/4.1-cte-membership-subqueries/status.md) | [#23750](https://github.com/juju/juju/pull/23750) landed; final SQL and scoped regression reconciled locally onto `d380e5e4fb` on 2026-11-18. Coordinate any branch work because ownership is not established. |
| [`4.1-dbaccessor-pool-cleanup`](../upstream/4.1-dbaccessor-pool-cleanup/status.md) | Landed upstream; retain recorded QA and PoC reconciliation limitations. |
| [`4.1-dbrepl-latest-row`](../upstream/4.1-dbrepl-latest-row/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-dbrepl-output`](../upstream/4.1-dbrepl-output/status.md) | Landed upstream; retain recorded QA and PoC reconciliation limitations. |
| [`4.1-dqlite-nullable-boolean`](../upstream/4.1-dqlite-nullable-boolean/status.md) | [#23759](https://github.com/juju/juju/pull/23759) merged 2026-12-08: CI-only restoration of logging and machine state coverage; remaining nullable-value and export-marker work is separate. |
| [`4.1-drop-iif`](../upstream/4.1-drop-iif/status.md) | [#23751](https://github.com/juju/juju/pull/23751) merged 2026-12-09; migration/controller QA and PoC comparison remain unverified. |
| [`4.1-install-dependencies`](../upstream/4.1-install-dependencies/status.md) | [#23838](https://github.com/juju/juju/pull/23838), head `8aae69f20c`: conflicts as of 2026-12-17; coordinate resolution, human re-review and current-head fresh-install QA. Simon's Go tool request was implemented and answered. |
| [`4.1-into-4.2`](../upstream/4.1-into-4.2/status.md) | Landed upstream; retain recorded QA and PoC reconciliation limitations. |
| [`4.1-keymanager-insert-id`](../upstream/4.1-keymanager-insert-id/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-lease-migration-tests`](../upstream/4.1-lease-migration-tests/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-lease-pin-conflict`](../upstream/4.1-lease-pin-conflict/status.md) | [#23729](https://github.com/juju/juju/pull/23729) landed; targeted conflict handling reconciled locally onto `d380e5e4fb` on 2026-11-18. The owner-uncertain branch record still shows an open snapshot. |
| [`4.1-local-secret-revisions`](../upstream/4.1-local-secret-revisions/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-lookup-key-not-null`](../upstream/4.1-lookup-key-not-null/status.md) | [#23724](https://github.com/juju/juju/pull/23724), head `4fd2870aa1`: coordinate ownership and the move to `main`, then migration QA. Reconcile the independent INT-key guard with exposure when they meet. Earlier approvals do not validate the new head. |
| [`4.1-lxd-default-bases`](../upstream/4.1-lxd-default-bases/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-model-config-precedence`](../upstream/4.1-model-config-precedence/status.md) | [#23683](https://github.com/juju/juju/pull/23683) landed; compare its view and import changes with the PoC equivalent before reconciliation. The owner-uncertain record still shows an open snapshot. |
| [`4.1-nullable-primary-keys`](../upstream/4.1-nullable-primary-keys/status.md) | [#23710](https://github.com/juju/juju/pull/23710) merged 2026-11-27 at `f5da06da5d`; compare final semantics with the PoC cherry-pick. Exposure remains separate. Owner's dirty record was not changed. |
| [`4.1-objectstore-conflicts`](../upstream/4.1-objectstore-conflicts/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-operation-query-portability`](../upstream/4.1-operation-query-portability/status.md) | [#23693](https://github.com/juju/juju/pull/23693) landed on 2026-11-24 at `9b2e784d3c`; compare the final estimator and NULL behavior with the PoC before reconciliation. Owner-held record remains stale. |
| [`4.2-postgresql-tests`](../upstream/4.2-postgresql-tests/status.md) | Transferred 2026-12-07 at local head `6e06052e2f`, identical to the superseded 4.1 branch. H3b generation, full-schema acceptance, suite enablement and CI remain incomplete. See the [integration plan](../upstream/4.1-postgresql-tests/integration-plan.md). |
| [`4.1-pr-description-guidance`](../upstream/4.1-pr-description-guidance/status.md) | [#23755](https://github.com/juju/juju/pull/23755) closed without merging on 2026-12-03; the team decided not to proceed at this time. |
| [`4.1-removal-force-boolean`](../upstream/4.1-removal-force-boolean/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-schema-dependency-order`](../upstream/4.1-schema-dependency-order/status.md) | Standalone [#23890](https://github.com/juju/juju/pull/23890) closed without merging on 2026-12-04; ordering continues in the combined layout proposal. |
| [`4.1-schema-layout`](../upstream/4.1-schema-layout/status.md) | [#23907](https://github.com/juju/juju/pull/23907) combines ordering and layout on `main`; conflicting, with bot suggestions, failed CI, review and QA outstanding. No separate ordering merge is required. |
| [`4.1-postgresql-tests-ci`](../upstream/4.1-postgresql-tests-ci/status.md) | Existing reservation only; no CI implementation. Coordinate its 4.2 continuation with its owner. |
| [`4.1-postgresql-tests-integration`](../upstream/4.1-postgresql-tests-integration/status.md) | Existing reservation only; no combined-fix implementation. Coordinate its 4.2 continuation with its owner and refresh the historical inventory. |
| [`4.1-secret-latest-revision`](../upstream/4.1-secret-latest-revision/status.md) | Pending; coordinate with the remote-secret review before dispatch. |
| [`4.1-sequence-upsert-target`](../upstream/4.1-sequence-upsert-target/status.md) | [#23731](https://github.com/juju/juju/pull/23731) landed at `e63bb20830`; checked allocator and retry coverage reconciled locally onto `d380e5e4fb`. Stage 6 fixture adaptations are recorded above for H4, without new skips. The owner-held record still describes the pre-merge state. |
| [`4.1-sql-standard-syntax`](../upstream/4.1-sql-standard-syntax/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-sql-test-literals`](../upstream/4.1-sql-test-literals/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-sqlite-integers`](../upstream/4.1-sqlite-integers/status.md) | Landed upstream; see the record and finding register for QA and PoC reconciliation. |
| [`4.1-ssh-host-key-conflict`](../upstream/4.1-ssh-host-key-conflict/status.md) | [#23807](https://github.com/juju/juju/pull/23807): two human approvals and a clean GitHub merge state; live QA, including Kubernetes, remains. No current reported CI failure. |
| [`4.1-storage-filesystem-attachment-row`](../upstream/4.1-storage-filesystem-attachment-row/status.md) | Coordinate the schema-changing [#23766](https://github.com/juju/juju/pull/23766) for `main`. Merge hold: preserve existing sharing behaviour; verify reattachment, migration recovery and functional QA. See the branch record for decisions and compatibility risks. |
| [`4.1-unitstate-relation-key`](../upstream/4.1-unitstate-relation-key/status.md) | [#23769](https://github.com/juju/juju/pull/23769) merged 2026-11-30 at `e101c64436`; reconcile its integer schema and import behavior with the PoC text workaround and assess mainline propagation. |
| [`4.1-x16-grouped-columns`](../upstream/4.1-x16-grouped-columns/status.md) | [#23784](https://github.com/juju/juju/pull/23784) merged 2026-12-11; compare its certificate-preserving result with the PoC. Multi-certificate manual QA predates the final head; automated CI coverage is separate. The owner-held record remains unchanged. |
| [`dqlite-returning-errors`](../upstream/dqlite-returning-errors/status.md) | Claimed keymanager follow-up is blocked by a SQLair SQLite row-iteration error. Retain the insert/lookup workaround; broader dependency and error-path acceptance remain incomplete. |
| [`4.1-controller-presence-test`](../upstream/4.1-controller-presence-test/status.md) | [#23885](https://github.com/juju/juju/pull/23885) merged 2026-12-15 as `0ce1fd39c3`; test-only synchronization fix. Owner-held record and reservation remain unchanged. |
| [`4.1-lease-migration-timestamps`](../upstream/4.1-lease-migration-timestamps/status.md) | [#23884](https://github.com/juju/juju/pull/23884) merged 2026-12-09; PoC reconciliation is separate. Production lease-expiry behavior is separate. |
| [`relation-hook-context-snapshot`](../upstream/relation-hook-context-snapshot/status.md) | [#23908](https://github.com/juju/juju/pull/23908) addresses ABA convergence with revisions, not hook read isolation. The 4.0 migration alias is a known, non-blocking edge case. The original incident cause remains unproven. |
| [`sqlair-agent-guidance`](../upstream/sqlair-agent-guidance/status.md) | Independent `AGENTS.md` proposal [canonical/sqlair#194](https://github.com/canonical/sqlair/pull/194); checks pass, human review pending. |
| [`sqlair-decision-records`](../upstream/sqlair-decision-records/status.md) | Planned canonical/sqlair `docs/decisions/` log with backfill; independent future proposal, no longer carried by the placeholder branches. Unclaimed. |
| [`sqlair-dollar-placeholders`](../upstream/sqlair-dollar-placeholders/status.md) | Primary proposal [canonical/sqlair#195](https://github.com/canonical/sqlair/pull/195): always emit `$N`. Two current-head human approvals; spelling CI depends on the existing `security.md` fix in [canonical/sqlair#194](https://github.com/canonical/sqlair/pull/194). Rerun against the updated base after it lands. Real-dqlite validation and issue reply recorded. |
| [Juju empty-collection membership (X2)](../upstream/sqlair-empty-in/status.md) | Planned Juju caller-level portability commit in PostgreSQL enablement (H3.1), not sqlair rendering or a mandatory separate PR. Required before affected H4 acceptance. Record path retained. |
| [`sqlair-placeholder-style`](../upstream/sqlair-placeholder-style/status.md) | Published comparison branch `placeholder-style-option` (per-`DB` style option), linked from the primary PR; no PR planned unless maintainers choose it. |

## D55 implementation review (2026-11-06)

The root-cause review was a design assessment, not fresh test, CI or QA
acceptance. Preserve the storage merge hold above. U21's integer-schema
rework and grouped-column certificate preservation supersede the earlier
boundary-only/syntax-only approaches. Branch records retain the details;
the [merged assessment](../UPSTREAM-DONE.md#d55-merged-implementation-assessment-2026-11-06)
explains why completed work should not be reopened merely for conversions.

## Nullable primary-key review split

The nullable primary-key stack was charm #23710 -> exposure #23723. Charm
merged at `f5da06da5d`; exposure needs coordinated reconciliation onto
`main` under the 2026-12-17 targeting decision. Verify current exposure
and lookup states before action.
Exposure owns the combined primary-key guard;
lookup #23724 owns an independent INT-key guard. When exposure and lookup
meet, regenerate the combined schema, remove the global guard's INT exemption
(retain only single-column INTEGER rowid keys), and run both guards. Do not
tighten it before lookup keys land or add the other concern to an independent
PR. Both U15 fixes are required for PoC bootstrap reintegration; charm alone
is insufficient.

## Mainline integration requests

The `4.1-into-4.2` integration [#23775](https://github.com/juju/juju/pull/23775)
merged into `main` on 2026-11-10; implementation, review and validation
history are in [UPSTREAM-DONE.md](../upstream/4.1-into-4.2/status.md#41-to-main-integration).
It included `4.1` through `bd36cef535`, not subsequent commits. At the
2026-11-10 snapshot `4.1` was at `79e9dbc31e`; assess remaining
merge-forward work against refreshed branch heads, not the landed proposal.
Live controller and migration QA for the integration were not recorded.

At `main` head `0483b81440`, four SQL `IIF` expressions remain in
`domain/model/state/controller/state.go` and
`domain/schema/controller/sql/0007-model.sql`. The cleanup in
[#23751](https://github.com/juju/juju/pull/23751) landed on `4.1` after
#23775. Prepare a separately scoped mainline cleanup
preserving behavior, or verify its inclusion in a later merge-forward.
Check current heads and obtain approval before publishing or merging.
The separate automated merge-forward proposal [#23709](https://github.com/juju/juju/pull/23709)
is contextual, not a user-owned review task.

## Candidates needing bounded scope before dispatch

These register findings are not ready-made assignments. Identify remaining
production paths, behaviour contracts and focused tests before branching;
split conflicts by operation and preserve retries, idempotency and errors.

| Finding | Candidate scope / next action |
|---|---|
| Schema definition order | Implemented as a standalone task, now carried by the [combined layout proposal](../upstream/4.1-schema-layout/status.md) for 4.2. The assembled table/view graph is acyclic apart from the valid `user` self-reference; model file grouping creates patch-level cycles. Keep explicit source ordering and its guards; this is a prerequisite for strict PostgreSQL generation, not a generic generator ordering solver. |
| X7 | #23751 landed on 4.1; compare the final SQL with the PoC and assess mainline propagation. Other X7 functions remain separate. |
| X24 | #23750 landed and was reconciled locally on 2026-11-18. Do not duplicate. |
| X3/X4, other upserts | Sequence allocation landed in #23731. Inventory any other remaining operations before dispatch; do not recreate that fix or combine unrelated conflict paths. |
| U11 watcher follow-up | Per-offer-connection remote watcher scoping is separate from #23688's offered-application scope. Agree the event/isolation contract and tests before dispatch. |
| X33 stored-bytes follow-up | A stored-bytes metric such as `pg_column_size` needs backend-aware state code; #23693's text-size work does not implement it. Scope separately, not as a mechanical rewrite. |
| Raw SQL to SQLair | Consider translating suitable raw queries, including test helpers, to SQLair instead of maintaining numbered placeholders. Inventory exceptions and agree scope and behavior before dispatch; keep this separate from the placeholder and ordering-checker work. |
| [Relation-settings hash serialization](#relation-settings-hash-serialization-2026-11-30) | Distinct databags can hash identically because the input does not preserve key/value boundaries. Unclaimed; separate from #23908. |
| [Empty cross-model application databags](#empty-cross-model-application-databags-2026-11-30) | Clearing the last application setting can leave stale keys on the receiving side. Unclaimed; separate from #23908. |
| [Charm downloads stall on an existing HA controller](#charm-downloads-stall-on-an-existing-ha-controller-2026-12-14) | Unclaimed Juju investigation. Reproduce concurrent downloads of the same charm and verify waiting installs resume after the fetch succeeds or fails. |
| [dqlite rollback during checkpoint](#dqlite-rollback-during-checkpoint-2026-12-19) | [canonical/dqlite#941](https://github.com/canonical/dqlite/issues/941): pre-existing rollback rejection can leave a transaction open on a reusable connection. Unclaimed; follow up separately from the follower-apply PR. |
| Controller presence test flake | Claimed and published as [#23885](https://github.com/juju/juju/pull/23885); see the branch record and evidence below. |
| Crossmodel-relation egress watcher test timeout | Jenkins build 40941 timed out in `TestWatchRelationEgressNetworks` while waiting for changestream idle after setup step 5. A local race run at `-count=20` passed; the cause and any relationship to #23805 remain unconfirmed. Investigate the watcher harness/transaction sequencing and establish reproducible stress evidence before dispatch. |

### dqlite rollback during checkpoint (2026-12-19)

The gateway can reject `ROLLBACK` while the checkpoint lock is held, leaving
the SQLite write transaction open. A controlled Go reproduction showed
`database/sql` reusing that connection with its transaction still active.
The behavior predates the follower-apply change and is a separate follow-up,
not a blocker for that PR. The reported Juju SIGSEGV remains unexplained;
no causal link to the rollback behavior has been established.

[canonical/dqlite#941](https://github.com/canonical/dqlite/issues/941)
includes C tests for current behavior and an example desired rollback
contract; the [local issue text](../upstream/dqlite-follower-apply/issue-checkpoint-rollback.md)
is retained. Determine the safe rollback and connection-lifetime contract
across dqlite and its clients before implementing a fix. Unclaimed; no
branch or implementation assigned.

### Charm downloads stall on an existing HA controller (2026-12-14)

During the [paired 4x4 benchmark setup](../investigations/dqlite-ha-write-performance.md#paired-benchmark-script-validation-2026-12-14-utc)
on stock `4.1` at `463510a07e`, all 16 machines started on an existing
three-voter controller. Units stayed at `agent initialising`, sampled
logs stopped at `downloading ... from API server`, and setup timed out.
The controller had served the same pinned source and sink revisions in
earlier models, but that does not prove that the charm objects for the
new models were locally available on every voter. This is a separate
Juju bug investigation; there is no evidence tying the stall to ZFS.

Start with one new model and one charm revision on an already-HA
controller. Compare one install with concurrent installs of the same
revision. Identify the serving API node, check per-model object
availability on each voter, and trace the in-flight fetch and any
waiters. Establish whether shared requests coalesce and whether waiters
resume after success, retry, or failure. Stop at a minimal reproducer
and a defined completion or error contract before proposing a fix.
Unclaimed; no branch or implementation assigned.

### Relation-settings hash serialization (2026-11-30)

The relation-state and unitstate hash writers concatenate each sorted key
and value with spaces. `{"x":"one y two"}` and `{"x":"one","y":"two"}`
therefore produce the same hash input. This predates
[#23908](https://github.com/juju/juju/pull/23908); the new revision is also
suppressed when the hash does not change.

Use an unambiguous canonical encoding in both write paths. Define how stored
hashes transition without losing notifications or treating every subsequent
identical write as a change. Test the formerly ambiguous pair and a true
no-op for both unit and application bags.

### Empty cross-model application databags (2026-11-30)

The CMR event's `application-settings,omitempty` drops an empty map, and
the receiving `setRelationApplicationSettings` treats an empty map as no
update even if it is delivered. Clearing the last key on the source can
therefore leave stale application settings on the receiver. This predates
[#23908](https://github.com/juju/juju/pull/23908).

Distinguish "no application update" from "replace with an empty bag" across
the wire and at the receiver. Verify both CMR directions and compatibility
with older peers; assert that clearing the last key removes it remotely
and that an unrelated update does not clear an existing bag. Source review
only; live reproduction not yet run.

### Controller presence test flake (2026-11-18)

The [#23838 unit-test job](https://github.com/juju/juju/actions/runs/44349342389/job/134960478649)
failed `TestWorker/TestNewConnectionTrackerBrokenImmediately` in
`internal/worker/controllerpresence/worker_test.go:291`: `connected` was
still true. The PR does not change this worker or its tests.

The test initially fills a buffered broken-connection channel, then sends a
second value. The second send can complete as soon as the worker receives
the first value, before `worker.go:249` stores `connected=false`. Its first
assertion therefore has no completion barrier. The later unit-presence mock
signal occurs after that store. The real `api.Connection.Broken` contract
uses a closed channel, rather than values sent to a buffered channel.

Contribute a separate focused test fix: retain coverage of a connection
breaking immediately after `IsBroken`, use a realistic closed channel and
wait for an observable worker action after the state update before asserting
the disconnected state. Preserve the presence-cleanup assertions. Verify
the normal and immediate broken-connection cases with race-enabled stress.
The CI failure is observed; local `go test -race -count=100` and
`-count=1000 -cpu=1,2,4` runs passed and did not reproduce it. This evidence
identifies a test ordering defect, not a confirmed production-worker bug.

D55 audit additions (2026-11-06). Each construct below remained in upstream
`4.1` at `148e09f015` and is masked in the PoC by a Stage 4 override,
generator rewrite or PoC-only commit (DIALECT.md section 4). The shared fix
must be valid SQLite and contain no PostgreSQL SQL. Base-DDL changes alter
the schema hash, so the 4.1 beta release policy applies.

References to removing PoC overrides below are reconciliation obligations
for the PoC integration owner after the shared fix lands, not instructions
to edit PostgreSQL paths in a stock-upstream breakout.

| Finding | Candidate scope / next action |
|---|---|
| X29 predicate-free joins | Five schema views: `v_model_all`, `v_secret_permission`, `v_secret_owner`, `v_machine_target_agent_version`, `v_unit_target_agent_version`. Use explicit `CROSS JOIN` (precedent X38, #23695). Coordinate `v_model_all` with #23751. Delete the matching override hunks afterwards. |
| X16 `v_user_last_login` | Remove the bare column from `controller/sql/0019-model-last-login.sql` while keeping a `time.Time`-scannable result on dqlite. Verify the last-login read paths on SQLite and dqlite. |
| Duplicate FK name | Rename one `fk_offer_connection_uuid` on `application_remote_consumer` (`0034-cross-model-relation.sql`). Name-only change; check that nothing refers to the name. |
| X31 constraint order | `v_application_constraint` orders by implicit `rowid`, and `GetApplicationConstraints` documents insertion order, so treat order as a contract. Add an explicit sequence column to `constraint_tag`, `constraint_space` and `constraint_zone`, written from the input slice index. Every writer (`application/state/application.go`, `machine/state/placement.go`, `model/state/model/state.go`) deletes and reinserts the whole list, so the index is enough; `network/state/space_remove.go` deletes single rows, which only leaves gaps. Order the view by the new column. Check that export and import preserve the order. Removes D17's PostgreSQL-only identity columns. |
| X7 remaining functions | `IFNULL` (4 files), `GROUP_CONCAT`, `INSERT OR IGNORE`, `DATETIME('now')` in removal and upgrade state. Port the non-lease parts of PoC `8930466847` per package. Separate from #23751 (`IIF`). |
| D16 lease time | Decided: keep database time. `lease/state` claim/extend use `datetime('now', $duration)` and `leaseexpiry` compares `expiry < datetime('now')`. Port `CURRENT_TIMESTAMP` for the comparison and compute the expiry from the database time read in the transaction (PoC 05-lease-db-time), keeping whole-second text. Do not port the PoC's earlier controller-clock binding. A clock that never runs faster than real time across leader changes, clock steps and outages (like the old Juju global clock) is a separate design for both backends. |
| Lease migration `date('now')` | `domain/lease/state/migration.go` selects leadership leases with `expiry >= date('now')`: midnight UTC today, so it also exports leases that expired earlier today. PostgreSQL accepts it only as a function-style cast. Confirm intent (likely `expiry > CURRENT_TIMESTAMP`, or all leases) and add a test with an expired lease. |
| X8 bare `user` | Quote `user` in seven state files and 15 schema DDL references. Valid SQLite; removes the generator's quoting. |
| X5 scalar `MAX` | `SetLastLogTransferTime` (`modelmigration/state/model/state.go`); use `CASE` as in PoC `1e25d5bf39`. |
| X2 empty `IN` | [Juju caller-level portability](../upstream/sqlair-empty-in/status.md), not a sqlair change or an established schema defect. Inventory empty/nil `IN` and `NOT IN` inputs and preserve each operation's contract. H3.1 defaults to a separate commit in PostgreSQL enablement before affected H4 acceptance, not a standalone PR. Extract existing-backend correctness bugs separately. PoC reconciliation then removes the Stage 3 X2 rewrite. |
| `BOOLEAN DEFAULT 0` | `flag.value` (`controller/sql/0016-flag.sql`); use `FALSE`. Audit seed rows that write `0` / `1` to `BOOLEAN` columns. |
| `STRFTIME` defaults (tentative, D56) | Seven `STRFTIME('%Y-%m-%d %H:%M:%f', 'NOW', 'utc')` defaults in `0003-changelog.sql`, `0001-changelog.sql`, `0015-charm.sql`, `0018-machine.sql` and `0028-cleanup.sql`. Possible change to `CURRENT_TIMESTAMP`, which is portable, always UTC, and matches the whole-second text that `DATETIME('now', 'utc')` already writes. Not committed: it drops millisecond precision on SQLite. No reader needs that precision today, but keeping it costs little (DIALECT.md section 4). Decide before proposing. |
| Charm `create_time` order | `GetLatestPendingCharmhubCharm` (`application/state/charm.go`) takes the first row of `ORDER BY c.create_time DESC`, which depends on the default because `setCharmState` omits `create_time`. Charms created at the same instant order arbitrarily, and import binds Go-formatted times into the same text column. Bind the time from the domain clock in UTC and add a deterministic tiebreak, or order by an explicit key. Independent of the `STRFTIME` decision. |
| X25 `allocate_public_ip` | Review with the #883 removal checklist, but do not mechanically change `INT` to `BOOLEAN`: SQLite `STRICT` rejects `BOOLEAN`. Resolve the schema, export/import and PostgreSQL override together under the [verification plan](#dqlite-1188-verification-and-cleanup-plan-2026-11-30). |

## PoC reconciliation handoff

Stock-upstream workers record source/merge revisions and integration
obligations in their branch records; they do not restack the PoC or
maintain PoC stage progress. The coordinator updates [PLAN.md](../PLAN.md)
when dependencies or priorities change. The integration owner follows
[UPSTREAM-INTEGRATION.md](../UPSTREAM-INTEGRATION.md) and records verified
reconciliation in [UPSTREAM-FIXES.md](../UPSTREAM-FIXES.md). Preserve U17's
combined-guard obligation, U11's independent reconciliation, and D43's
charm/exposure comparison against the eventual landed result.

The PostgreSQL regression branch and deferred stream-shutdown work are
[separate infrastructure work](../upstream/4.2-postgresql-tests/status.md),
not requirements for individual upstream SQL/schema breakouts. Dbrepl
remains outside the PoC scope.

## Dispatch

Use the [upstream-breakout skill](../.github/skills/upstream-breakout/SKILL.md)
for selection and reservations, the branch record for its task contract,
and the [validation guide](../.github/skills/upstream-breakout/references/validation.md)
for stock-upstream checks. Daily summaries synchronize the dashboards;
branch workers maintain only their assigned records and review artifacts.
