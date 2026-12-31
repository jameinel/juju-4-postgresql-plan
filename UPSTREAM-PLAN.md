# Upstream work: dashboard and reservations

Coordinator dashboard for stock-upstream Juju, SQLAir and dqlite work. Read
[AGENTS.md](AGENTS.md), the selected `upstream/<branch>/status.md` and the
target checkout's guidance before acting. Branch records own execution
details. The tables here are dated summaries, not live GitHub state, and give
no permission to take over another owner's worktree.

| Need | Document |
|---|---|
| Order of the move to 4.2 | [MIGRATION-4.2.md](MIGRATION-4.2.md) |
| Next independent breakout | [Priority queue](#breakout-queue) and [claims](#breakout-claims) |
| Finding details and unranked candidates | [UPSTREAM-CANDIDATES.md](UPSTREAM-CANDIDATES.md) |
| Finding IDs and PoC provenance | [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md) |
| Landed work | [UPSTREAM-DONE.md](UPSTREAM-DONE.md) |
| PostgreSQL PoC | [PLAN.md](PLAN.md) |
| Earlier dashboards | [2026-12-29](history/upstream-plan-2026-12-29.md), [2026-11-11](history/upstream-plan-before-branch-records-2026-11-11.md) |

## Purpose and SQL/schema acceptance

These breakouts bring SQL and schema improvements found by the PostgreSQL PoC
into stock upstream Juju. The deliverable is correct, explicit SQL and
appropriately typed schemas on SQLite and dqlite, not PostgreSQL support. Do
not add PostgreSQL-specific SQL, backend switching, runtime dependencies or a
PostgreSQL test requirement. PostgreSQL can expose ambiguity, but does not
define Juju's domain semantics.

The separate
[PostgreSQL test infrastructure](upstream/4.2-postgresql-tests/status.md)
has PostgreSQL in scope. Its requirements do not apply to these breakouts.

**Fix the SQL or schema root cause, not just the Go conversion boundary.** A
successful bind, scan or round trip does not show that the stored type, the
query semantics or the SQL is correct. Do not keep an incorrectly typed
column by adding Go formatting or parsing, and do not hide a type mismatch
with a cast. For example, U21 stores integer relation IDs as integers; legacy
text-key conversion belongs in import, not in every read and write.

Boundary conversions remain right for genuine legacy import and export, or
for external API compatibility. Documented driver-defect workarounds have
their own rationale and removal condition; they are not precedent for masking
schema defects. Scoped tooling, decoding and driver fixes stay as scoped.

Before implementing, check that the prescribed approach addresses the
underlying issue. PoC implementations are evidence, not mandatory designs. If
a task says to preserve a representation or avoid schema changes but that
leaves the root problem in place, stop and ask the user. Do not follow a
conflicting prescription silently or expand the breakout. Release-policy and
compatibility checks in the validation guide still apply.

Acceptance requires explaining how the actual SQL or schema change removes
the issue, and validating behavior on SQLite and real dqlite. Passing those
tests alone does not demonstrate portable SQL, because both accept the same
permissive constructs. PostgreSQL execution is optional; ask the user when it
is needed, report it separately, and never infer it from SQLite or dqlite
results.

## Target branch

Juju 4.1.0 is released. By user direction on 2026-12-17 and 2026-12-29:

- Work with a schema change targets `main`, which is 4.2. Released base
  schema files do not change.
- Work without a schema change may target 4.1 only when the user has reviewed
  it and agreed that it belongs there. Being eligible is not a decision to
  land it.
- Branch names and record paths keep their `4.1-` prefix after a retarget.

All schema-changing PRs now target `main`. The only PR still aimed at 4.1 is
juju/juju#23838, which has no schema change; see
[step 5 of the migration plan](MIGRATION-4.2.md#5-review-what-still-targets-41).

## Working agreement

- Do not use Node.js or Perl in this workflow, including ad hoc scripts. Use
  direct file tools and repository tooling.
- Refresh and record the target base before starting. Check current code and
  open reviews for completed work first.
- Start each independent branch from that base. Continue open reviews on
  their existing branches. Do not duplicate landed work or reuse its branch.
- Assign one branch and worktree per owner. Never switch, reset or rebase
  another owner's checkout. A worktree's presence is not permission to
  modify it.
- Place new worktrees under the primary checkout's `.worktrees/`. For a 4.1
  or 4.0 base, share the bundled dqlite with a `_deps` symlink to
  `../../_deps`; do not download it again. `main` has no `_deps` and links
  the host's `libdqlite` package instead.
- `go` is a snap on this host. Never redirect its output, or that of `make`
  targets that run it, straight to a file: AppArmor silently discards it and
  the exit code is unaffected. Use
  `set -o pipefail; go test ... 2>&1 | tee "$LOG"`.
- Keep one review concern per branch. Shared generated files are an
  integration conflict, not a reason to stack independent reviews.
- Use the APIs, schema layout, helpers and test infrastructure in the target
  branch. Do not import PoC ancestry or runtime code.
- Stop for unresolved behavior, unexpected dependencies or ownership
  conflicts. Do not weaken tests to make a patch pass.

The [validation guide](.github/skills/upstream-breakout/references/validation.md)
covers dispatch and validation.

## Open pull requests

GitHub snapshot: 2026-12-30 03:42 UTC, updated for the push to juju/juju#23907
and the close of juju/juju#24053 shortly afterwards.
Ten PRs are open: seven Juju, two SQLAir and one dqlite. None
is established as ready to merge. Skipped checks are not passes, and an
approval on an older head does not validate the current one.

| Branch / PR | Target, head | State and next action |
|---|---|---|
| [`4.2-raw-sql-placeholders`](upstream/4.2-raw-sql-placeholders/status.md) juju/juju#24054 | `main`, `161647626a` | **Human response needed.** Seven unanswered comments from gfouillet (2026-12-15) on `scripts/sqlplaceholdercheck/main.go`: four requests, three suggestions. Conflicts in 7 files. LXD charm deployment failed. |
| [`4.1-schema-layout`](upstream/4.1-schema-layout/status.md) juju/juju#23907 | `main`, `c4dc482eb9` | Rebased onto current `main` and pushed; mergeable. Live QA passed and the description was corrected (2026-12-30). No human review or reviewers requested. Eight unanswered Van Cleef suggestions (2026-12-04). CI: required checks pass after a rerun on 2026-12-30; only the non-required export-version check fails. |
| [`4.2-crossmodel-secret-revisions`](upstream/4.1-crossmodel-secret-revisions/status.md) juju/juju#24161 | `main`, `568fa639fe` | Evaluate one Van Cleef issue (2026-12-17): whether `GetSecretRemoteConsumer` must also filter on `offer_connection_uuid`. No human review or reviewers requested. Export-version check failed. |
| [`4.1-storage-filesystem-attachment-row`](upstream/4.1-storage-filesystem-attachment-row/status.md) juju/juju#23766 | `main`, `8a3b3120b2` | **Merge hold.** Preserve existing sharing behavior; verify reattachment, migration recovery and functional QA. pedramktb's thread is unresolved. JAAS smoke and export-version checks failed. |
| [`4.1-application-exposure-scope`](upstream/4.1-application-exposure-scope/status.md) juju/juju#23723 | `main`, `9f8fe0ac5a` | Live controller and migration QA at this head. Bot feedback answered. Only two checks reported. Awaiting review. |
| [`4.1-lookup-key-not-null`](upstream/4.1-lookup-key-not-null/status.md) juju/juju#23724 | `main`, `8b1d2ce29c` | Live bootstrap and migration QA at this head. Approved on older heads. Only two checks reported. |
| [`4.1-install-dependencies`](upstream/4.1-install-dependencies/status.md) juju/juju#23838 | **4.1**, `8aae69f20c` | Stays on 4.1 (user decision 2026-12-29). Resolve conflicts in `go.mod` and `go.sum`, then human re-review and fresh-install QA. |
| [`sqlair-dollar-placeholders`](upstream/sqlair-dollar-placeholders/status.md) canonical/sqlair#195 | `main`, `ae3d19efe2` | Two human approvals. Its spelling check fails until canonical/sqlair#194 lands; rerun then. |
| [`sqlair-agent-guidance`](upstream/sqlair-agent-guidance/status.md) canonical/sqlair#194 | `main`, `c37313253b` | Checks pass. Awaiting human review. |
| [`dqlite-follower-apply`](upstream/dqlite-follower-apply/status.md) canonical/dqlite#940 | `main`, `04e4416d71` | Stops followers rereading the schema on every commit. **Explain the one-voter SIGSEGV before recommending it.** Rerun the failed GCC job: its test compiles none of the changed files. No human review or reviewers requested. See the [dqlite track](MIGRATION-4.2.md#dqlite-track-follower-schema-rereads). |

juju/juju#24140 (`usertimeupdater`, by SimonRichardson) is context only. The
[local review](upstream/4.1-pr-24140-usertimeupdater/status.md) is not a
reservation.

### Rules that span branches

- **Primary-key guards.** juju/juju#23723 owns the combined primary-key guard,
  and #23724 owns an independent guard for INT keys. When both are present,
  regenerate the combined schema, remove the combined guard's INT exemption
  (keep only single-column `INTEGER` rowid keys) and run both guards. Do not
  tighten it before the lookup keys land, or add the other concern to either
  PR.
- **Schema layout.** juju/juju#23907 carries definition order and directory
  layout together. The move must keep patch bytes and hash inputs unchanged.
  SQL changes stay out of it.
- **Released export format.** The 4.1 export types do not change. Schema
  changes convert data in the 4.1-to-4.2 transform.

## Breakout queue

Priority for new work on `main` (2026-12-30), not merge order. Start with
the first unclaimed, unblocked row, **even if the next step is a discussion**.
**Ready** means the linked scope is agreed. **Needs decision** means propose
an answer and ask before reserving. **Blocked** means wait for the named
prerequisite. [Claims](#breakout-claims) take precedence over this snapshot.

| Rank | Finding and scope | State | Why now / next step |
|---|---|---|---|
| 1 | [X18 ignored constraint errors](UPSTREAM-CANDIDATES.md#x18-ignored-constraint-errors) | Ready | Ranked first by the user, 2026-12-31. Start with the net node insert in `ensureFutureUnitNetNode`: it fails at least 377 tests on PostgreSQL, 359 with no other known cause. |
| 2 | [X29 joins without a predicate](UPSTREAM-CANDIDATES.md#x29-joins-without-a-predicate) | Ready | Five views prevent schema loading. Preserve the one outer join. |
| 3 | [X16 `v_user_last_login`](UPSTREAM-CANDIDATES.md#x16-v_user_last_login) | In review | Claimed; juju/juju#24182 opened 2026-12-30. See the [branch record](upstream/4.2-x16-user-last-login/status.md). |
| 4 | [Duplicate foreign key name](UPSTREAM-CANDIDATES.md#duplicate-foreign-key-name) | In review | Claimed; juju/juju#24183 opened 2026-12-31. See the [branch record](upstream/4.2-duplicate-foreign-key-name/status.md). |
| 5 | [X31 constraint order](UPSTREAM-CANDIDATES.md#x31-constraint-order) | In progress | Claimed; scope agreed 2026-12-31. See the [branch record](upstream/4.2-x31-constraint-order/status.md). |
| 6 | [X25 `allocate_public_ip`](UPSTREAM-CANDIDATES.md#x25-allocate_public_ip) | Needs decision | Agree on nullable Boolean storage and export compatibility while retaining SQLite `STRICT`. |
| 7 | [X8 unquoted `user`](UPSTREAM-CANDIDATES.md#x8-unquoted-user) | Ready | Decided 2026-12-31: one PR that quotes all 77 references, including the schema files, without waiting for juju/juju#24054. |

These can proceed alongside the independent harness. Ranks 2 to 5 address
schema loading without PoC overrides; X25 concerns data fidelity, and X18 and
X8 affect many tests. See the [harness record](upstream/4.2-postgresql-tests/status.md).
Coordinate overlapping file moves with juju/juju#23907; use stock `main`,
not the layout PR or the PoC as a base. The coordinator updates this queue
at handoff; the following inventory is not a second priority list.

## Work without a pull request

| Task | State and next action |
|---|---|
| [`4.2-postgresql-tests`](upstream/4.2-postgresql-tests/status.md) | Rebuilt on juju/juju#23907 and pushed to the fork at `c757ef72ce` (2026-12-31). The shared suites run on PostgreSQL, with 1,723 failures from stock SQL and test data; the goal is zero. To be split into driver and generator, generated schemas, and suites. Waits for juju/juju#23907, juju/juju#24054 and canonical/sqlair#195. See [how to merge this](upstream/4.2-postgresql-tests/status.md#how-to-merge-this). |
| Portable test fixes ([decision](upstream/4.2-postgresql-tests/status.md#decisions-user-2026-12-30)) | Unclaimed, no branch. Port the test fixes from the PoC: about 80 of the 92 commits in `pg-poc-4.2/05-queries..06-test-harness`. They remove the known failures that come from SQLite-specific test data. |
| [Empty-collection membership (X2)](upstream/sqlair-empty-in/status.md) | Unclaimed. A separate PR, not part of the PostgreSQL test PR (user, 2026-12-31). Fails 182 tests on PostgreSQL. |
| [`4.1-dummy-load-charm`](upstream/4.1-dummy-load-charm/status.md) | Validated live and published to Charmhub edge. PR deferred while the charm is used for load tests. |
| [`4.1-secret-latest-revision`](upstream/4.1-secret-latest-revision/status.md) (U19) | Claimed 2026-12-30 on `main`. The user waived the wait for #24161, which edits neither production file. |
| [`dqlite-returning-errors`](upstream/dqlite-returning-errors/status.md) | Blocked: SQLAir loses a SQLite row-iteration error. |
| [`4.1-dqlite-ha-teardown`](upstream/4.1-dqlite-ha-teardown/status.md) | Reproduction only. Monitor juju/juju#24100; a fix is a separate decision. |
| [`sqlair-placeholder-style`](upstream/sqlair-placeholder-style/status.md) | Comparison branch linked from canonical/sqlair#195. No PR planned. |
| [`sqlair-decision-records`](upstream/sqlair-decision-records/status.md) | Planned, unclaimed. |
| [`4.1-postgresql-tests-ci`](upstream/4.1-postgresql-tests-ci/status.md), [`4.1-postgresql-tests-integration`](upstream/4.1-postgresql-tests-integration/status.md) | Reservations only; nothing implemented. |

## Breakout claims

The coordinator serializes reservations. Re-read this section and the branch
record before reserving, and record the owner here before starting. Paused or
blocked work stays claimed. Release or transfer a claim only with the owner's
or user's authorization. Absence from these tables does not show that an
existing branch is unowned; confirm before takeover.

### Active

| Task record | Owner session |
|---|---|
| [`4.2-x18-ignored-constraint-errors`](upstream/4.2-x18-ignored-constraint-errors/status.md) | `e824d07e-1b17-4098-8e5f-338527bb113f` (2026-12-31) |
| [`4.2-x31-constraint-order`](upstream/4.2-x31-constraint-order/status.md) | `d56fb582-26da-443e-b44e-b88850742c06` (2026-12-31) |
| [`4.2-x16-user-last-login`](upstream/4.2-x16-user-last-login/status.md) | `8d0d15ff-eba9-44ed-9786-0359243b2c68` (user-directed, 2026-12-30); was `d65bd220-d2c4-44f8-9b84-144fe6df7ee7` |
| [`4.2-x29-joins`](upstream/4.2-x29-joins/status.md) | `a2438492-5ce9-4c6d-9b62-572dc083652c` (2026-12-30) |
| [`4.2-duplicate-foreign-key-name`](upstream/4.2-duplicate-foreign-key-name/status.md) | `9acc3352-f9f4-4804-9e11-ff41bc6449ea` (2026-12-31) |
| [`4.2-raw-sql-placeholders`](upstream/4.2-raw-sql-placeholders/status.md) | A session the user started on 2026-12-30 to answer the review; was `232d3a7c-b42f-4cb3-96e6-cebc7a0ecd73` |
| [`4.1-secret-latest-revision`](upstream/4.1-secret-latest-revision/status.md) | `e1a9f932-9fea-41ef-85dd-999226721f89` (user-directed, 2026-12-30) |
| [`4.1-schema-layout`](upstream/4.1-schema-layout/status.md) | Going to a separate session (user, 2026-12-30); was `da709086-878a-463e-988a-dd325a2f386f`, then the 4.2 move session |
| [`4.1-storage-filesystem-attachment-row`](upstream/4.1-storage-filesystem-attachment-row/status.md) | `fc0b395c-35d9-4277-ba1d-3bc4779db286` |
| [`4.1-install-dependencies`](upstream/4.1-install-dependencies/status.md) | `07dde829-85a3-4c53-9fd0-e784ccd783db` |
| [`4.2-postgresql-tests`](upstream/4.2-postgresql-tests/status.md) | `62af6ae5-c490-4814-81cb-fc81265c7ff4` (user-directed, 2026-12-30); was `4b0c0c9d-3004-473a-8657-65da19cad31b` |
| [`4.1-postgresql-tests-ci`](upstream/4.1-postgresql-tests-ci/status.md) | `0ec926e6-3858-4f43-bc9c-658024127e88` |
| [`4.1-postgresql-tests-integration`](upstream/4.1-postgresql-tests-integration/status.md) | `0ec926e6-3858-4f43-bc9c-658024127e88` |
| [`4.1-dqlite-ha-teardown`](upstream/4.1-dqlite-ha-teardown/status.md) | `f17415ed-fce5-4bac-9da3-7ad9704939a2` |
| [`4.1-dummy-load-charm`](upstream/4.1-dummy-load-charm/status.md) | `fb3f3783-02df-4eda-b407-59f007c5366c` |
| [`dqlite-returning-errors`](upstream/dqlite-returning-errors/status.md) | `5c146e30-8df6-4d36-b037-f217ca4b7036` |
| [`dqlite-follower-apply`](upstream/dqlite-follower-apply/status.md) | `70849323-c253-4da2-ab1c-4bc3dd8d7378`, continuing `9140050b-3426-4935-a09a-547bdd82a72e` |
| [`sqlair-agent-guidance`](upstream/sqlair-agent-guidance/status.md) | `7bbea3b5-54ae-4766-8d29-6c2f341eda69` |
| [`sqlair-dollar-placeholders`](upstream/sqlair-dollar-placeholders/status.md) | `7bbea3b5-54ae-4766-8d29-6c2f341eda69` |
| [`sqlair-placeholder-style`](upstream/sqlair-placeholder-style/status.md) | `7bbea3b5-54ae-4766-8d29-6c2f341eda69` |

Three open PRs were never reserved here. Two branch records name the session
that retargeted them on 2026-12-17:
[`4.1-crossmodel-secret-revisions`](upstream/4.1-crossmodel-secret-revisions/status.md)
`f6934e55-e4a8-443d-84d8-6ee711332b6c` and
[`4.1-lookup-key-not-null`](upstream/4.1-lookup-key-not-null/status.md)
`c2d75808-b831-48bf-ad58-a2f2f644b4e5`. The record for
[`4.1-application-exposure-scope`](upstream/4.1-application-exposure-scope/status.md)
names none. Confirm all three before changing those branches.

### Finished, not released

The work has landed or closed. The reservations stay until the user or owner
releases them.

| Task record | Outcome | Owner session |
|---|---|---|
| [`4.0-machine-provisioner-retry`](upstream/4.0-machine-provisioner-retry/status.md) | juju/juju#24084 landed | `7d23d956-96b9-4830-9089-2e51488b8f88` |
| [`4.1-boolean-and-aggregate-literals`](upstream/4.1-boolean-and-aggregate-literals/status.md) | juju/juju#23809 landed | `9c43947c-a0e6-40c2-a3dc-af93e0bbe9a8` |
| [`4.1-cmr-ingress-order`](upstream/4.1-cmr-ingress-order/status.md) | juju/juju#23805 landed | `a738cfe3-142f-4810-a9ec-22d6556fb5ec` |
| [`4.1-controller-presence-test`](upstream/4.1-controller-presence-test/status.md) | juju/juju#23885 landed | `df17884f-b667-42da-a8d1-e4b4f898678d`; follow-up `52899ed5-0213-4e1e-b5fd-de434c656882` |
| [`4.1-controllerupgrader-stream-result`](upstream/4.1-controllerupgrader-stream-result/status.md) | juju/juju#23806 landed; live QA not recorded | `533e88e8-ff4b-44c8-82d0-d01fac7ff80b`; follow-up `17daff25-b14a-4ac3-a5f7-bcf4c44ab416` |
| [`4.1-lease-migration-timestamps`](upstream/4.1-lease-migration-timestamps/status.md) | juju/juju#23884 landed | `3affe058-7602-478e-8c64-1de89f410003`; review `97f3867c-9eb3-49b2-b87e-97947334c78b` |
| [`4.1-raw-sql-placeholders`](upstream/4.1-raw-sql-placeholders/status.md) | juju/juju#24051 closed for #24054 | `209582e1-3544-4cdb-bcf3-cb554929bf87` |
| [`4.1-raw-sql-placeholders-indirect`](upstream/4.1-raw-sql-placeholders-indirect/status.md) | juju/juju#24052 landed | `209582e1-3544-4cdb-bcf3-cb554929bf87` |
| [`4.1-schema-dependency-order`](upstream/4.1-schema-dependency-order/status.md) | juju/juju#23890 closed for #23907 | `298b7b55-c2d5-4ee7-ba8c-573f1ced04fc`; follow-up `da709086-878a-463e-988a-dd325a2f386f` |
| [`4.1-sqlair-query-pilot`](upstream/4.1-sqlair-query-pilot/status.md) | juju/juju#24053 closed unmerged | `8e05f332-d625-426f-9c20-17420160bc72` |
| [`4.1-ssh-host-key-conflict`](upstream/4.1-ssh-host-key-conflict/status.md) | juju/juju#23807 landed; live QA not recorded | `dbd7747e-8c2d-4b78-8994-1cd20589b8ab` |
| [`4.1-unitstate-relation-key`](upstream/4.1-unitstate-relation-key/status.md) | juju/juju#23769 landed | `750b409e-35d5-4196-9b64-56ee36a49f56` |
| [`4.1-x16-grouped-columns`](upstream/4.1-x16-grouped-columns/status.md) | juju/juju#23784 landed | `48eb9888-f082-47eb-a43f-75ac280c4a3e` |

Other landed branches are listed in [UPSTREAM-DONE.md](UPSTREAM-DONE.md). A
landing does not establish functional QA or PoC integration.

## PoC reconciliation

Workers record source and merge revisions and integration obligations in
their branch records. They do not restack the PoC. The integration owner
follows [UPSTREAM-INTEGRATION.md](UPSTREAM-INTEGRATION.md) and records
verified results in [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md). The
[reconciliation onto `main`](UPSTREAM-FIXES.md#onto-main-at-a6056f4a692f-2026-12-29)
lists what the 4.2 PoC takes from upstream and what it still carries.

## Dispatch

Use the [upstream-breakout skill](.github/skills/upstream-breakout/SKILL.md)
to select from the [queue](#breakout-queue) and agree any open scope before
reservation. Daily summaries refresh this dashboard; branch workers maintain
only their own records and review artifacts.
