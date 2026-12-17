# Juju 4 on PostgreSQL: proof-of-concept plan

Status: **active PoC; milestone contracts being refined**.

Read [AGENTS.md](AGENTS.md) for shared direction and document ownership.
For PoC sessions, read this file and the named stage/task's references.
For upstream-only 4.1 work, start at [UPSTREAM-PLAN.md](UPSTREAM-PLAN.md)
and use the target repository's guidance instead; this file's session,
environment and validation instructions do not apply to that work.
Current instructions supersede handoffs; open choices are not instructions.

## Goal and scope

This proof of concept has four outcomes:

1. A functioning PostgreSQL-backed controller suitable for benchmarking
   and comparative testing.
2. SQL portability findings that expose accidental dqlite dependencies
   and incomplete architectural assumptions.
3. Concrete, independently reviewable fixes for upstream Juju 4.1.
4. A Juju 4.1-based branch that can run the domain test suite against
   PostgreSQL to maintain SQL consistency as future changes land.

Compare three cases (D38): a pinned stock upstream Juju build, the PoC
build using dqlite, and the same PoC build using PostgreSQL. Record the
source revisions and deployment configurations. Upstream fixes as they
become ready; their release value does not depend on finishing the PoC.

In scope (D1): LXD machine controllers including controller HA, fresh
bootstrap only, and an external PostgreSQL reached via a URL. dqlite
remains the default and keeps working.

Out of scope: Kubernetes controllers, migrating a dqlite controller,
`dbrepl` / `dbreplaccessor`, credential rotation, the controller-charm
relation, production hardening and performance optimisation. Benchmarking
and comparative testing are in scope; workload-specific acceptance still
needs agreement. Test-suite performance work for the PostgreSQL regression
branch described below is also in scope.

### PostgreSQL SQL-regression branch

The approved branch graph, schema-layout prerequisite, implementation stages
and upstream landing gates are recorded in the
[PostgreSQL integration plan](upstream/4.1-postgresql-tests/integration-plan.md).
The following retains the scope contract and historical PoC evidence.

Bootstrapping remains a higher priority than this outcome. As the breakouts
in [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md) and
[UPSTREAM-PLAN.md](UPSTREAM-PLAN.md) progress, retain a path to a Juju
4.2-based branch containing only the infrastructure needed to run tests
against PostgreSQL, selected through an environment variable. Do not base
this branch on the PoC stack or include pending independent SQL/schema fixes.
The goal is repeatable regression validation of SQL consistency,
independent of PostgreSQL controller runtime support. Include the
SQL-owning infrastructure and worker packages outside `./domain/...`
identified by N16; a domain-only run leaves coverage gaps.

The eventual PR check must take **under 30 minutes**, preferably **under
15 minutes**. Measure the complete selected job, including database setup,
compilation and cleanup, on documented hardware and configuration before
adopting that gate. Passing a smaller smoke selection does not establish
this target. This is a desired end state, not an already available check
or a new acceptance requirement for each individual upstream breakout.

#### Infrastructure workflow discussion (2026-11-11)

The branch was originally reserved at `bd970f693c`. On 2026-11-12 the user
approved central `JUJU_TEST_DATABASE` / `JUJU_TEST_POSTGRESQL_URL` selection
and a separate first-class schema-layout prerequisite. Layout and central
configuration commits are published on the fork; PostgreSQL execution and
CI/integration implementation remain pending.
The [integration plan](upstream/4.1-postgresql-tests/integration-plan.md) and
[branch record](upstream/4.2-postgresql-tests/status.md) own current progress,
measurements, worktree details and remaining driver/schema/CI decisions.
The [X2 empty-collection fix](upstream/sqlair-empty-in/status.md) belongs in
Juju callers, not sqlair. H3.1 is a checkpoint before affected H4 acceptance,
not a mandatory separate PR: include behavior-preserving caller changes
as a distinct PostgreSQL-enablement commit, outside H3 schema generation.
Extract existing-backend correctness bugs separately.

### Shared SQL/schema fixes versus PostgreSQL support

The PoC's PostgreSQL runtime, driver, generated DDL and harness remain in
scope here; they are not requirements for upstream 4.1 breakouts. Those
breakouts, including work now targeting 4.2, deliver SQL/schema correctness
on SQLite and real dqlite under
[the upstream acceptance contract](UPSTREAM-PLAN.md#purpose-and-sqlschema-acceptance)
(D55), without PostgreSQL-specific SQL or support infrastructure.

**Upstream targeting decision (2026-12-17):** Unmerged 4.1 branches with
schema changes are to target `main` for 4.2; branches without schema changes
remain possible 4.1.1 work. See the
[upstream targeting decision](UPSTREAM-PLAN.md#unmerged-sql-and-schema-targeting-2026-12-17).
This changes the expected upstream availability of exposure, lookup keys and
remote-secret schema work; it does not change the PoC's 4.1 base or establish
their integration. Any 4.1 backport requires a separate decision.

For shared findings, determine the intended domain type and query semantics
before choosing a fix. Correct an incorrect declaration or SQL construct
rather than merely making Go bind/scan it successfully. Keep genuine
legacy/API conversions at compatibility boundaries. A PoC workaround or
PostgreSQL pass is evidence, not proof that the shared root cause is fixed
or a mandatory upstream design. Correctly modeled text, such as U3's full
unsigned node IDs, must not be changed to signed integers just because Go
uses a numeric type.

Preserve historical PoC results and identify any remaining schema correction
separately. The upstream integer relation-key correction has replaced the
PoC's U21 decimal-text implementation; full integration validation remains.
Do not silently rewrite the PoC stack to mirror a revised upstream design;
use the existing ownership and reconciliation procedure. Ask when a task's
prescribed approach conflicts with the root-cause goal rather than widening
its scope.

### PoC schema alignment (2026-11-20)

Adopt the current upstream breakout decisions in the PoC: explicit
dependency-valid SQLite/dqlite source order, followed by the mechanical move
under `domain/schema/dqlite/`, with PostgreSQL assets beside it under
`domain/schema/postgresql/`. The actual branch names are
[`4.1-schema-dependency-order`](upstream/4.1-schema-dependency-order/status.md)
and [`4.1-schema-layout`](upstream/4.1-schema-layout/status.md).
The locally verified reference heads are `b622931495` and `9c8f98cd16`;
layout is now stacked on ordering. Their records describe publication and
review, not completed PoC integration.

**Upstream landing decision (2026-12-03):** Review ordering and layout
together in [juju/juju#23907](https://github.com/juju/juju/pull/23907),
for 4.2 (`main`). On 2026-12-04 the combined PR was retargeted to `main`;
the separate ordering PR closed without merging. The combined head still
conflicts and needs a coordinated rebase and fresh validation. This changes
the upstream availability of the prerequisite, not the PoC's local
implementation or validation evidence. The PostgreSQL regression branch
must reconcile its older 4.1-based prerequisite plan with the combined
4.2 landing; a new
harness target or 4.1 backport has not been agreed.

The PoC source ordering/layout and strict PostgreSQL generation are
implemented locally through `09=893eb9105d`. D10 is amended: definitions
are split and ordered at source, then `pgschemagen` preserves that order
and rejects unresolved dependencies instead of repairing them.
Patch-level grouping cycles do not imply cycles in the underlying object
graph. Keep genuine dialect translation, exact-match overrides and the
existing changelog visibility contract.

The bounded [`02-04-schema-alignment` task](stages/02-schema-move.md#02-04-schema-alignment)
owns the implementation and acceptance contract across Stages 2 and 4,
including replay of later schema fixes and overrides. Planning was
initially authorized alone; the subsequent dispatch implemented and
validated the task on 2026-11-20, using only approved fresh test namespaces.
Both 142-package race-enabled sweeps passed with `-p 4`: real dqlite in
7m34s and PostgreSQL in 16m12s, retaining existing skips/deferred coverage.
Source ordering changes hashes; layout preserves its parent's patch bytes
and hashes. The upstream base remains `d380e5e4fb`; independently owned
branches and historical databases are unchanged. No publication is
authorized. The assigned task record owns detailed evidence and is linked
from [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md#poc-schema-alignment-2026-11-20).

## Milestones

| Milestone | Completion | Main stages |
|---|---|---|
| Runtime integrated | Bootstrap and namespace/worker lifecycle work; required compatibility checks pass. | 5–8 |
| Functional single controller | End-to-end lifecycle passes on PoC dqlite and PostgreSQL, including the dedicated cross-model secrets fix (D40). | 5-CMR, 6, 9 |
| First comparison | Run the agreed workload on stock upstream, PoC dqlite and PoC PostgreSQL; record correctness and performance evidence. | 9, [comparison contract](BENCHMARKS.md) |
| Juju controller HA | Three Juju controllers share one writable PostgreSQL primary; controller loss/rejoin preserves operation. | 10 |

The first comparison precedes HA (D39). Read-replica routing and PostgreSQL
primary failover experiments are not part of Stage 10. PostgreSQL model
import/export is deferred (D40); shared fixes must still preserve upstream
import/export compatibility.

Portability findings and upstream 4.1 fixes are continuing deliverables,
not a final stage after HA. Record unfixed findings as well as fixes.
D42 defines the Stage 8 entry gate separately from functional acceptance.
Benchmark workloads and unresolved worker contracts still require approval
before their corresponding execution tasks begin.

## Context map

| Read | When |
|---|---|
| This file + named [stage](stages/) | Every session; current task, branch and stop conditions. |
| [DECISIONS.md](DECISIONS.md) | Only cited D*/N* entries; before proposing a change to them. |
| [DIALECT.md](DIALECT.md) | Relevant X* entries when changing SQL or diagnosing backend differences. |
| [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md) | Evolving findings, provenance, upstream and PoC reconciliation status. |
| [UPSTREAM-INTEGRATION.md](UPSTREAM-INTEGRATION.md) | Integration agent: reusable procedure for bringing landed fixes into the PoC. |
| [UPSTREAM-PLAN.md](UPSTREAM-PLAN.md) + linked branch record | Upstream dashboard/reservations and branch-owned tasks; upstream agents do not need this PoC plan. |
| [OPERATIONS.md](OPERATIONS.md) | Building, testing, regenerating or operating the PoC. |
| [Stage 6 task/results detail](stages/06-compatibility.md) | Selected compatibility task or validation run. |
| [BENCHMARKS.md](BENCHMARKS.md) | Designing or executing the three-way comparison. |
| [Cross-model secrets](investigations/crossmodel-secrets.md) | U11 design/fix task (done; cherry-picked under D43). |
| [PostgreSQL controller startup](investigations/postgresql-controller-startup.md) | Deferred investigation of a failed HA join and possible shutdown/rejoin behavior. |
| [ANALYSIS.md](ANALYSIS.md), [history/](history/), [handoffs/](handoffs/) | Exploration rationale or historical evidence only; not prerequisite reading unless a task cites a section. |

## Repositories

Open `~/dev/go/src/github.com/juju/juju` as the workspace. PoC sessions
work in its `.worktrees/postgresql-poc` checkout (`origin=jameinel/juju`).
Keep PoC work in one tree. Dedicated worktrees are allowed for
upstream-only review branches (N11) and for Stage 6 test-repair workers
(N18), not extra PoC trees. Plans live in `.worktrees/planning`
(`origin=jameinel/juju-4-postgresql-plan`, branch `main`); grant session
access if needed. Never commit plan documents to the code repository.

## Starting a session

Prompt: "Read .worktrees/planning/PLAN.md, work in
.worktrees/postgresql-poc, and run task <id> in Stage <N>. Use <controller>
to host PostgreSQL if needed. Stop after that task."

A dispatchable task needs a branch, prerequisites, code entry points,
approved behaviour, bounded changes, checks and stop conditions. Clarify
missing inputs; do not ask an executor to design and implement a backlog.

## Session protocol

Do not use Node.js (`node`) or Perl (`perl`) in this workflow, including
ad hoc file-editing or validation scripts. Use direct file tools and
repository-provided tooling instead.

1. Read this plan, the named task and its required references, plus the
   code repository's root and applicable nested `AGENTS.md` guidance.
2. Check both repositories' status and branch tips. Do not overwrite
   another session's changes or infer current state from an old commit log.
3. Work on one task. Route necessary earlier-stage fixes to their owning
   branch; stop for new scope or design choices rather than expanding the
   task. Do not weaken assertions or add skips merely to get a green run.
4. Confirm open choices with the user before implementation; record only
   confirmed decisions in DECISIONS.md. Distinguish a proposed fix from an
   approved one, and implemented work from verified work.
5. Keep one PoC implementation/restack stream. Upstream-only fixes may
   run concurrently in dedicated worktrees under [UPSTREAM-PLAN.md](UPSTREAM-PLAN.md)
   (N11), and Stage 6 test-repair workers in theirs (N18); do not switch
   or restack another owner's tree. Concurrent PostgreSQL test runs may
   share the server while their `-p` values sum to at most 8; bootstrap,
   benchmarks, stress and full sweeps need it alone (N19). Run multiple
   packages from one `go test` invocation with `-p 4` to `-p 8`; tests
   within a package run
   serially, so packages one at a time are several times slower
   ([OPERATIONS.md](OPERATIONS.md#postgresql-test-runs)). Bound every run
   and check its progress at least every two minutes
   ([OPERATIONS.md](OPERATIONS.md#bounded-runs-and-check-ins), N13).
6. Classify every change made to get PostgreSQL working, whether in code,
   tests or schema:
   - `bug`: the dqlite behaviour is wrong today.
   - `latent`: dqlite is right today only because of SQLite leniency (type
     affinity, coercion, double-quoted strings) or a test that ignores an
     error.
   - `portability`: valid on dqlite and only invalid on PostgreSQL.

   Put each `bug` and `latent` change in its own commit, apart from
   PoC-only changes, so it can be proposed upstream on its own. Add it to
   UPSTREAM-FIXES.md, together with defects found but not fixed. Record
   `portability` changes in the stage's findings and register independently
   useful upstream candidates in UPSTREAM-FIXES.md. A portability
   classification does not exclude a shared SQL improvement from upstream,
   or make PostgreSQL-only support appropriate there. Record every SQLite /
   PostgreSQL difference behind a change, or found and not yet handled,
   in DIALECT.md, including driver workarounds.
7. Before ending an implementation session:
   - Update current PoC task status, blockers and revision-specific evidence
     in its assigned stage. The coordinator updates this summary table.
     Upstream workers update their branch record instead. Fold handoffs into
     current documents; history must not be the only place the next task is
     defined.
   - Keep useful exploration history in a linked reference, not the next
     task's mandatory context. Avoid duplicating commit inventories.
   - Commit only assigned planning files under AGENTS.md's shared Git rules.
     Push approved planning/code commits under the publication and stack
     workflows. Documentation/design sessions do not restack code.

## Synchronizing upstream and PoC work

UPSTREAM-PLAN.md summarizes upstream work; each linked `status.md` owns its
execution details. Stock-upstream workers record discoveries, source/merge
revisions and reconciliation obligations there, without updating this plan
for every review, test or commit.

At handoff, landing or a requested daily sweep, the coordinator updates this
plan only when upstream work changes PoC priorities, dependencies, milestone
gates or integration obligations. Preserve the existing PoC operating
contracts and distinguish upstream landing from verified PoC integration.
The integration owner follows UPSTREAM-INTEGRATION.md, updates the affected
stage and finding/register evidence, then reports what the coordinator must
reflect here. No upstream or PoC owner edits another owner's active record
without coordination.

## Local 4.1 rebuild (2026-12-04)

The ten local PoC stages are rebuilt on upstream `4.1` at `fe1be69516`.
The 2026-12-04 rebuild was at `09=0069ff69af`; the SQLair positional
binding restack below supersedes those local tips. At the 2026-12-05
pre-push check, the published top remained `09=f3340c6710`, and the pool
experiment was left untouched.
The PoC remains on 4.1 until upstream creates an official `4.2` branch;
the separate retarget of juju/juju#23907 to `main` does not change this.

2026-12-04 tips: `00=2e59ba00fe`, `01=d7d55d1c5c`, `02=60970a7696`,
`03=3271e56d7c`, `04=0edd6407ea`, `05=4515b068f6`, `06=0a98bfbce9`,
`07=a976a28d96`, `08=a56c5b4250`, `09=0069ff69af`. Recovery tags
`pg-poc-before-upstream-41ce95aba3/*` preserve all ten starting refs.
`pg-poc-before-upstream-fe1be69516/*` preserves the intermediate
`41ce95aba3` stack before replaying the late CLI and documentation batch.

The replay preserves the four Stage 9 checkpoints, upstream relation
settings revisions and recovery changes, and the PoC exposure and charm
ordering changes through the current 4.0.17 import boundary. Stage 2's
layout move still preserves its parent's ordered patch bytes. Stages 4
and 5 regenerate PostgreSQL DDL, including UTC expiry values for the
new issued-token trigger. Stage 5 also fixes an existing test compile
failure against the current removal state API. Stage 6 keeps the new
sequence rollback, secret reservation, and unit removal checks portable.

Focused SQLite, real-dqlite, and PostgreSQL evidence is in the
[Stage 6 record](stages/06-compatibility.md#41-rebuild-2026-12-04).
Full backend sweeps, functional bootstrap, and final acceptance remain
open. Obtain separate approval before publishing any rebuilt ref.

### SQLair positional binding restack (2026-12-05)

The local stack uses the approved head of canonical/sqlair#195 through a
temporary `github.com/jameinel/sqlair` replacement. Stage 3 includes the
raw-placeholder changes from juju/juju#24051 and juju/juju#24052, and
passes SQLair's native numbered parameters to pgx without rewriting `?`.
The separate empty-membership workaround remains.

Tips at that restack: `00=2e59ba00fe`, `01=d7d55d1c5c`, `02=60970a7696`,
`03=b956541b66`, `04=8fa650e1d9`, `05=430b0bf3f5`,
`06=7044bb1a73`, `07=89e6a494f0`, and `08=09=c86110d274`.
The checksum, query, fixture and test checkpoints were redistributed to
their owning stages. At the pre-push check, the local top tree was
identical to published `09=95cafa4e25`, and the redistributed refs had
not been pushed. Tags
`pg-poc-before-redistribution-20261205/00` through `/09` preserve the
published tips.

Focused SQLite, real-dqlite and PostgreSQL checks and full static analysis
passed, with the skips and exact revisions recorded in
[Stage 6](stages/06-compatibility.md#native-sqlair-bindings-2026-12-05).
The remaining fixture and indirect-caller audit, full backend sweeps,
PostgreSQL stress and functional bootstrap are not complete. Replace the
fork pin with the canonical landed revision when available.

### Provisioning readiness restack (2026-12-05)

After the backend sweeps and PostgreSQL bootstrap at `09=51a23ec847`,
the user requested a bounded machine-start wait in Stage 1 and a local
restack. Current local tips are `00=2e59ba00fe`, `01=72552c2583`,
`02=e4fb42e001`, `03=1b61d3e08c`, `04=984e8b276c`,
`05=d2f16a242f`, `06=81c2c219bf`, `07=9ba65f8a3b`, and
`08=09=c8dd46a41f`. All later commits were preserved and the only
top-tree change is the provisioning script. Recovery tags are
`pg-poc-before-provision-wait-20261205/01-provision` through
`/09-bootstrap`. These tips have not been published.

The [Stage 1 record](stages/01-provision.md#machine-readiness-fix-2026-12-05)
describes the fix and validation limits. The
[controller](stages/09-bootstrap.md#retained-postgresql-controller-2026-12-05)
ran unchanged binaries built at `51a23ec847`; previous sweeps and
bootstrap remain evidence for that revision, not the new tip. Both test
controllers and the dedicated PostgreSQL hosting model were subsequently
destroyed.

### PoC and PostgreSQL test harness alignment (2026-12-04)

- **Schema source order is already aligned locally.** PoC Stage 2 orders
  the SQL before moving it; Stage 4 preserves that order and rejects
  unresolved dependencies. The independent harness has the same contract
  on its own ordering/layout commits (`b622931495`, `9c8f98cd16`). Adopt
  the combined upstream layout once it is in the chosen base rather than
  adding a translator ordering pass. [juju/juju#23907][schema-layout-pr]
  is still in review on `main`; neither a 4.1 harness backport nor a
  harness retarget has been agreed. Keep the PoC on 4.1 until the official
  4.2 branch exists.
- **Use SQLair's native positional binding.**
  [canonical/sqlair#195][sqlair-placeholders-pr] is approved at
  `ae3d19efe2c69a284cd017da4cbdea19c2a0e1ea`, not merged. It emits `$N`
  and binds positionally without a dialect selector. The PoC now uses the
  approved head through a temporary fork pin; the independent harness
  remains on its separately managed dependency. The PoC no longer rewrites
  named or `?` placeholders; see the restack and evidence above. Switch to
  the canonical landed revision and complete the remaining raw and
  indirect caller audit. The harness tracks adoption under
  [H2.1][harness-h21].
- **Empty membership is separate.** The PoC still rewrites `IN ()` and
  `NOT IN ()`; the harness does not. Keep the PoC shim until the
  [H3.1 caller fixes][harness-h31] are reconciled and validated, including
  empty inputs on write paths. SQLair #195 does not change this contract.
- **Use landed fixes before copying PoC variants.** The harness base is
  `59dcd6d951`, which includes model-config precedence but predates the
  landed operation estimator, integer relation keys, charm keys and
  ingress ordering. The PoC already uses the upstream estimator
  (including its NULL handling), integer relation keys and charm keys.
  Keep the portable estimator and integer-key tests. Ingress already
  orders CIDRs upstream; the PoC still carries an explicit projection and
  broader test coverage. Application exposure scope and cross-model
  secret revision selection still have PoC changes while their upstream
  proposals are open. Pending charm insertion order is a separate PoC
  behavior, not part of the landed charm-key fix.
- **Reconcile generator inputs, not generated snapshots.** The PoC still
  has seven PostgreSQL overrides: predicate-free joins, latest-login
  aggregation, nullable Boolean representation, implicit constraint
  list order, and a duplicate foreign-key name. Use shared fixes where
  they preserve behavior, including timestamp scanning and constraint
  list order through import/export. Keep actual dialect translation and
  verify changelog visibility in commit order, not just DDL application.
  The harness has named patch sources and strict generation, but its
  current H3b work does not yet generate and apply the complete schema.
  Its test-only fresh-schema/idempotence contract, shared suite opt-in
  and pending CI are not PoC runtime bootstrap or upgrade support. Keep
  those acceptance gates separate.

[schema-layout-pr]: https://github.com/juju/juju/pull/23907
[sqlair-placeholders-pr]: https://github.com/canonical/sqlair/pull/195
[harness-h21]: upstream/4.1-postgresql-tests/integration-plan.md#h21-adopt-upstream-sqlair-placeholders
[harness-h31]: upstream/4.1-postgresql-tests/integration-plan.md#h31-juju-empty-collection-membership

## 4.1 refresh and workaround review (2026-11-30)

The local PoC stack has been rebased onto `96b6d6f80d`, including dqlite
`v1.18.8`, #23710 and #23769. Its top at that checkpoint was
`09=d7d2c436e9`.
This is not yet a completed integration: the semantic audit and final-tip
acceptance gates remain open. The published and local stacks have diverged;
preserve both and obtain separate approval before any push.

The [upstream review checklist](UPSTREAM-PLAN.md#dqlite-1188-verification-and-cleanup-plan-2026-11-30)
owns the proposed dependency and workaround checks. Coordinate their
results with the existing branch owners; do not assume the release alone
resolves SQLair's separate error path or authorizes changing open PRs.
Initial probes found both PoC defect-expecting sentinels fail with the
local 1.18.8 library in the expected direction. The nullable Boolean
cleanup has since passed focused checks; other rows in the verification
matrix remain open.

Pre-rebase snapshot (2026-11-30): local and remote upstream `4.1` both
resolve to `96b6d6f80d5e55632b051ce47012a9c17bb9ff8f`. The PoC checkout
is clean at `09=893eb9105d`, still based on `d380e5e4fb`. Recovery tags
`pg-poc-before-upstream-96b6d6f80d/00-base-fixes` through
`/09-bootstrap` preserve the ten recorded stage tips. The dependency
artifact and its provenance limitation are recorded in the initial probes.

The incoming batch includes #23683, #23693, #23805, #23710 and #23769.
The Stage 2 merge preview reports a modify/delete conflict on the old
`0027-agent-version.sql`: upstream changed `v_model_config`, while the
PoC ordering commit split and moved that file. The later PoC commit
`d962d6315e` also changes this view. The complete Stage 9 preview has
additional conflicts. `git cherry` identifies PoC `11ed998c78` as
patch-equivalent to an upstream charm import fix; its treatment still
needs verification. These previews are not a completed semantic mapping.

The user subsequently directed resolution of the remaining conflicts and
continued progress. The rebase completed, retaining the upstream model
config view, integer relation keys and legacy import conversion, together
with the PoC's unmerged exposure work. Adjacent stage ancestry checks pass.
Stages 05 through 09 are `fc52b9bc40`, `368c87890b`, `7618a1b0e4`,
`84a791356d` and `d7d2c436e9`, respectively. Recovery tags preserve both
the original and pre-cleanup tips. No branch was pushed.

The nullable Boolean casts were removed in Stage 5 after positive tests on
the bundled library; Stage 6 makes the upstream integer-key test portable.
Stage 6 also repairs PostgreSQL fixture and schema inspection failures in
the upstream operation-size estimator tests.
Focused evidence is in [Stage 5](stages/05-queries.md#4-1-refresh-2026-11-30)
and [Stage 6](stages/06-compatibility.md#4-1-refresh-2026-11-30).
The keymanager insert/lookup workaround remains because SQLair loses a
SQLite iteration error. Full build, static analysis, stress, full backend
suites, schema upgrade/hash checks and functional bootstrap have not been
completed at this tip. The generated trigger template also produces trailing
spaces, so whole-stack `git diff --check` reports two generated lines.

1. Establish an exclusive PoC integration window and inspect clean status,
   actual stage tips, upstream changes since the old base, existing
   cherry-picks and the four Stage 9 checkpoints. Preserve every stage tip
   and uncommitted work, following
   [UPSTREAM-INTEGRATION.md](UPSTREAM-INTEGRATION.md). Record the pinned
   base, dependency provenance, affected commits and recovery refs.
2. Verify the bundled library and each defect on stock 4.1 before deciding
   which PoC workarounds are obsolete. In particular, retain positive
   regression coverage for `RETURNING` errors and NULL fidelity; a deleted
   sentinel is not a passing regression test. Identify remaining PostgreSQL
   portability and schema requirements independently.
3. Inventory all intervening landed fixes, comparing actual semantics and
   tests, including #23693, #23805, #23710 and #23769. Reconcile U21's
   integer schema and import compatibility instead of retaining the PoC's
   decimal-text workaround. Preserve unmerged D43 changes and mixed-commit
   residuals; do not disturb other owners' branches. Resolve the schema
   ordering/layout conflicts explicitly, retaining dependency order,
   PostgreSQL generation and supported upgrade/hash behavior.
4. Restack the single PoC stream onto the pinned base using the exceptional
   stack procedure. Remove only demonstrated duplicates or independently
   approved obsolete workarounds; keep surviving fixes in their owning
   stages. Regenerate schemas and overrides, compare generated exports and
   import/recovery representations, and verify adjacent branch ancestry.
   Keep the existing SQLite `STRICT` constraint table: its
   `allocate_public_ip` cannot simply become `BOOLEAN`. Retain the
   PostgreSQL Boolean override unless a compatible replacement is agreed.
   This question does not by itself block the upstream refresh.
5. At the final top, build and run affected tests on SQLite, real dqlite
   and PostgreSQL, proving backend selection and the actual linked dqlite
   version. Run the existing agreed final-tip full build and suite on each
   applicable backend, recording skips and failures. Re-run the applicable
   functional milestone checks; previous bootstrap and sweep results are
   revision-specific. Update the finding register and affected stage records
   with source and final revisions, residuals and evidence; only then mark
   the base and fixes integrated. Stop and ask on semantic, ownership,
   schema-evolution or destructive-resource decisions.

Do not treat this plan as authorization to change another owner's worktree,
publish, merge, or run destructive cleanup. Dispatch bounded verification
and integration tasks after coordination and any required design decisions.

## Status

| # | Stage | Branch | Status |
|---|---|---|---|
| - | Plan documents | plan repository `main` | in review |
| 00 | [Base fixes](stages/00-base-fixes.md) | `pg-poc/00-base-fixes` | done, in review |
| 01 | [PostgreSQL provisioning script](stages/01-provision.md) | `pg-poc/01-provision` | in review (also carries the D52 cleanup tool) |
| 02 | [Source ordering and schema layout](stages/02-schema-move.md) | `pg-poc/02-schema-move` | Source ordering/layout implemented; final-tip alignment validated at `09=893eb9105d`, local only |
| 03 | [PG driver, positional bindings, errors](stages/03-driver.md) | `pg-poc/03-driver` | Native SQLair binding at `3eeb933148`; temporary fork pin |
| 04 | [PG schema generation](stages/04-schemagen.md) | `pg-poc/04-schemagen` | Strict source-order validation at `5832c5c9b8`; D56 and later overrides preserved; validated through `09=893eb9105d`, local only |
| 05 | [Query portability fixes](stages/05-queries.md) | `pg-poc/05-queries` | X37/X38, U11, 05-SECRET-X16, 05-BOOT-FIXES, 05-X16-rest, 05-unitstate-relation-key, 05-lease-db-time, U24 and U25 done; U15 cherry-picked (D43), U16 reconciled with upstream |
| 06 | [PG test harness](stages/06-test-harness.md) | `pg-poc/06-test-harness` | Backend re-sweeps passed at `09=51a23ec847`; skip classification and remaining fixture checks are open |
| 07 | [`db-backend` / `db-url` config plumbing](stages/07-config.md) | `pg-poc/07-config` | in review |
| 08 | [PG dbaccessor worker and bootstrap](stages/08-dbaccessor.md) | `pg-poc/08-dbaccessor` | Runtime integration done; per-model pool limit added locally at `e61b01df84`, with live HA validation outstanding |
| 09 | [Single-controller functionality and comparison](stages/09-bootstrap.md) | `pg-poc/09-bootstrap` | D54 checks passed on both backends; single-controller mixed benchmarks complete through 16 models; migration into PostgreSQL and cross-controller status remain open |
| 10 | [Juju controller HA, shared PG primary](stages/10-ha.md) | `pg-poc/10-ha` | three-node pilots and exploratory comparisons complete; full HA acceptance remains open |
| 11 | [Future work](stages/11-future-work.md) | n/a | not planned |

On 2026-12-10, local stages 08 and 09 both advanced to `e61b01df84`;
their published tips remain `25819a65ce`. See the [Stage 08
record](stages/08-dbaccessor.md) and [connection-management
outline](investigations/database-connection-management.md). The separate
pool experiment branch remains unchanged.

Next:

1. Complete the outstanding verification for the
   [local 4.1 rebuild](#local-41-rebuild-2026-12-04) and the remaining
   [workaround review](#41-refresh-and-workaround-review-2026-11-30)
   before publication. The remaining items below retain their own
   priorities and ownership.
2. Review the local [`02-04-schema-alignment` result](stages/02-schema-move.md#02-04-schema-alignment)
   and its dated final-tip acceptance, then obtain separate exact-content
   approval before publication. Do not import the separately owned PostgreSQL
   harness or redistribute Stage 9 checkpoints as part of this task.
3. Agree the workload, scale, repetitions and acceptance thresholds for the
   formal [comparison contract](BENCHMARKS.md). Exploratory single- and
   three-controller runs are recorded in [Stage 10](stages/10-ha.md) and
   the [public benchmark archive](benchmarks/README.md); they do not
   establish the formal comparison or HA acceptance.
   [D54 run 6](stages/09-bootstrap.md#run-6-approved-remainder-of-d54-2026-11-18)
   passed scoped correctness on PostgreSQL and dqlite at `09=a1a9610167`
   on 2026-11-18/19, including persistence, multi-unit secrets, restart,
   normal model teardown and namespace isolation. All approved disposable
   resources were removed; no historical schemas were targeted.
   The user made the separately investigated consumer-token mismatch
   nonblocking. Both consumers were healthy in this run, but that does not
   resolve the independent
   [hook-context snapshot design](upstream/relation-hook-context-snapshot/status.md)
   investigation. No token fix or performance comparison was performed.
4. Redistribute the four Stage 9 review checkpoints into their owning
   layers. The Stage 6 repair batches,
   resource-list assertion repair, nullable-BOOLEAN fix and catalog-query
   fix are integrated. The charm-removal timestamp fixture passes on all
   three backends; see
   [Stage 6 evidence](stages/06-compatibility.md#upstream-rebase-2026-11-11).
   The landed batch is reconciled locally onto upstream `d380e5e4fb`;
   [new revision-specific evidence](stages/06-compatibility.md#upstream-rebase-2026-11-18)
   records the sweeps at `09=68a0a25a99` and the fixture repairs.
   The [static-analysis follow-up](stages/06-compatibility.md#static-analysis-follow-up-2026-11-18)
   records the documentation/test-only cleanup and complete configured
   static-analysis pass at `09=a1a9610167`.
   Skips, the three import packages (D40), `domain/recovery/state` and
   06-schema-skip remain explicit coverage gaps. Preserve the
   [repair handoff](handoffs/2026-11-10-stage-6-parallel-repairs.md)
   and revision-specific evidence. Follow changed-layer validation after
   redistribution, then obtain approval before republishing the local stack.
5. Continue the Stage 5 upstream breakouts scoped in
   [UPSTREAM-PLAN.md](UPSTREAM-PLAN.md#branch-summaries),
   respecting current claims and the D55 review. Storage #23766 has a
   user-requested merge hold pending attachment-invariant investigation and
   rework, not an instruction to merge the deterministic-row version.
   U21's integer-schema rework landed as #23769 and is reconciled locally;
   certificate-preserving grouped-column work landed as #23784 on
   2026-12-11. Compare its final result with the PoC before claiming
   reconciliation. Alongside
   these, audit the `0` / `1` seed
   rows written to `BOOLEAN` columns (UPSTREAM-PLAN.md D55 audit table).
   The landed CTE-membership, lease-pin, controller-export, U20 and sequence
   fixes were reconciled into the local PoC on 2026-11-18; see the
   [source mapping](UPSTREAM-FIXES.md#poc-reconciliation-onto-d380e5e4fb-2026-11-18).
   The subsequently landed operation estimator #23693 and CIDR ordering
   #23805 must be compared with the PoC before reconciliation is claimed;
   see the [landing mapping](UPSTREAM-FIXES.md#upstream-fix-register).
   Record the new sequence/export fixture adaptations with the existing
   H4 shared-suite enablement scope; neither is a new stock-backend bug.
   No owner-held upstream branch was changed or republished.
6. Continue the approved
   [PostgreSQL test-infrastructure checkpoints](upstream/4.1-postgresql-tests/integration-plan.md).
   Schema layout, central backend configuration and H2 driver/schema
   plumbing are published on the fork; focused H2 PostgreSQL acceptance
   passed. Full-schema execution, CI and combined-fix integration remain
   unfinished. Keep these branches independent of PoC runtime acceptance.
7. Later, investigate the
   [PostgreSQL controller startup failure](investigations/postgresql-controller-startup.md)
   observed during HA unit addition, and separately test shutdown/rejoin.
   Controller 2 recovered after an agent restart, but the cause is not
   established. This is deferred, not authorization to investigate or
   implement now. Require per-controller authenticated API readiness
   before further HA benchmarks; Stage 10 acceptance remains open.

Stage 5 fixes are validated on PostgreSQL at the 09 tip, not at 05:
`JUJU_POSTGRESQL_TEST_URL` has no effect before the Stage 6 harness.

Previous local tips (2026-11-20, base `d380e5e4fb`, local only):
`00=eb241e7bc7`, `01=14abbf3201`, `02=24450383b5`, `03=5a19411afd`,
`04=5832c5c9b8`, `05=8018adefce`, `06=5fc2a29785`, `07=797f37b005`,
`08=7d44e4df90`, `09=893eb9105d`. Recovery tags
`pg-poc-before-schema-alignment-a1a9610167/00-base-fixes` through
`/09-bootstrap` preserve all ten pre-alignment tips. The source-order
parent of the mechanical layout is tagged
`pg-poc-schema-alignment-source-order` (`dda958e1a5`). Every adjacent
stage's ancestry is verified; schema and full-sweep acceptance is in the
[alignment record](stages/02-schema-move.md#final-integration-and-acceptance-2026-11-20).

Previous local tips (2026-11-18, base `d380e5e4fb`):
`00=eb241e7bc7`, `01=14abbf3201`, `02=db349a2433`, `03=3df21588fc`,
`04=3cec77ac4a`, `05=815db8ae37`, `06=5ae72ebf74`, `07=e8ab655255`,
`08=dcd03ff354`, `09=a1a9610167`. Recovery tags
`pg-poc-before-upstream-d380e5e4fb/00-base-fixes` through `/09-bootstrap`
preserve all ten pre-rebase tips. Tags
`pg-poc-before-static-analysis-68a0a25a99/00-base-fixes` through
`/09-bootstrap` preserve the ten pre-cleanup tips, including the
`09=68a0a25a99` sweep revision. The four Stage 9 review checkpoints remain
in place, and the database-pool experiment branch is unchanged.
See the [reconciliation record](UPSTREAM-FIXES.md#poc-reconciliation-onto-d380e5e4fb-2026-11-18)
and [Stage 6 evidence](stages/06-compatibility.md#upstream-rebase-2026-11-18).
Full configured static analysis passed at `09=a1a9610167`; optional
`govulncheck` was unavailable and did not run. Scoped D54 correctness passed
on both backends in run 6; performance comparison remains unrun.

Previous local tips (2026-11-11, base `bd970f693c`):
`00=b5e5c7f644`, `01=cc4e33a336`, `02=11c1c182dd`, `03=6ef34e58cd`,
`04=c0f57b0134`, `05=6630d3b862`, `06=0b4dbfbcae`, `07=c26d84b91a`,
`08=06d2a16bdb`, `09=f3340c6710`. The original stage tips are tagged
`pg-poc-before-upstream-bd970f693c/00` through `/09`.
See [reconciliation evidence](UPSTREAM-FIXES.md#poc-reconciliation-onto-bd970f693c-2026-11-11).
The prior 05–09 tips are also preserved under
`pg-poc-before-nullbool-75223c/05` through `/09`.

Previous local tips (2026-11-10, base `5259edff43`):
`00=3133b016cc`, `01=8edc93c531`, `02=e7b50aad4f`, `03=92bf73a157`,
`04=f957a3ae5e`, `05=274e1a2e02`, `06=af63bd985a`, `07=1d2b6a37c0`,
`08=3a0450153f`, `09=45744e912e`. Stage 9 also carries four review
checkpoint commits awaiting redistribution. Step 0 and all six repair
batches are committed.
The removed worker branches were created from the earlier verified
Step 0 tip `09=0bb336f089`.
See [the repair run](stages/06-compatibility.md#parallel-repair-run-2026-11-10-in-progress)
for evidence. Check remote refs for publication status before acting.

Previous local tips (2026-11-09, base `5259edff43`):
`00=3133b016cc`, `01=8edc93c531`, `02=e7b50aad4f`, `03=92bf73a157`,
`04=f957a3ae5e`, `05=76aac853dd`, `06=ebba92514b`, `07=fae300116a`,
`08=09=a3818782aa`. D56 and the D16 lease-clock correction are restacked
through Stage 9. At `09=a3818782aa`, `go build ./...` and both affected
lease packages passed with `-race` on SQLite, real dqlite and PostgreSQL;
an invalid-URL probe proved both database suites selected PostgreSQL.
The 146-package PostgreSQL re-sweep completed in 21m50s: 108 packages
passed, 35 failed and three had no tests; 170 leaf tests were skipped.
See [Stage 6](stages/06-compatibility.md#postgresql-re-sweep) for the
failure inventory and coverage gaps. This is not a passed readiness gate.
At the previous `09=0aed8123db`,
`go build ./...` passed; the focused charm
ordering tests passed with `-race` on PostgreSQL and dqlite, the
controller/model PostgreSQL schema comparison passed, and the legacy
import delta test passed on dqlite. An invalid-URL probe confirmed that
the state suite selected PostgreSQL. See [Stage 4](stages/04-schemagen.md)
for the earlier affected package results and remaining recreation
requirement, and [Stage 5](stages/05-queries.md#05-lease-db-time-lease-times-from-the-database-clock-done)
for the lease validation and outstanding checker findings.

The published tips before the lease restack were `04=f957a3ae5e`,
`05=efc7f1d195`, `06=b17e623484`, `07=b785b0b27d`,
`08=09=0aed8123db`. Before the D56 restack on 2026-11-09 they were
`04=53a0bf03d9`, `05=640d3bcabf`, `06=4b1a462df0`, `07=008f3fcf15`,
`08=09=760f3b675f`. An earlier set was `05=3a8f0090c2`,
`06=add66191aa`, `07=d700353eb0`, `08=09=eac5b916c7`. Previously verified
on PostgreSQL (server `lxd36-pgtest`,
disposable profile, then unit-test profile): the D42 entry packages,
sweep 2 over 139 packages at `08=ba634a0f13` (37 failing, classified in
[Stage 6](stages/06-compatibility.md#postgresql-sweep-2)), the secret
and unitstate re-run at `05=3a8f0090c2`, the N17 benchmarks at
`08=eac5b916c7`, and the 05-X16-rest and 05-unitstate-relation-key
packages at `09=760f3b675f`. Bootstrap runs 2 and 3 are in
[the run log](stages/09-bootstrap.md#09-functional-run-log).

On 2026-11-05 the stack was rebased from the bottom onto upstream 4.1
`5259edff43` (was `a8591fe1b8`), dropping the commits that landed
upstream ([reconciliation record](UPSTREAM-FIXES.md#poc-reconciliation-onto-5259edff43-2026-11-05)).
The PostgreSQL DDL was regenerated at Stage 4, and U15 (juju/juju#23710,
#23723) and U16 (juju/juju#23728) were cherry-picked onto Stage 5 under
D43 with a second regeneration. The published tips from that rebase were
`00=3133b016cc`, `01=bd7b6cb0f0`, `02=8f1c3532d6`, `03=e13f3d1ba6`,
`04=4248ede57c`, `05=52b6ba047c`, `06=a7dc3099c3`, `07=b0829f3cca`,
`08=98847cacb4` (verified on the remote on 2026-11-05).
Old tips are tagged `pg-poc-base-a8591fe1b8/<stage>`.
New upstream-only branches base on `5259edff43` or later 4.1.

Historical (before the rebase): 09-functional run 1 failed on U15
(nullable primary key for the wildcard exposed endpoint, X44) and U16
(`RegisterAgentBinary` after a conflict, X18); see
[the run log](stages/09-bootstrap.md#09-functional-run-log). U15 is split
into two upstream reviews: `4.1-nullable-primary-keys` keeps the charm-key
fix in juju/juju#23710; `4.1-application-exposure-scope` is stacked on it
and owns the wildcard exposure fix and combined primary-key guard. The
split and second PR are committed locally and refreshed onto upstream
`8369e6e2a9` (`charm=ba21f48ad3`, `exposure=f31de64e52`), published as
juju/juju#23710 and juju/juju#23723 after explicit approval; both are
now cherry-picked onto Stage 5 (above). See [the review scope](UPSTREAM-PLAN.md#nullable-primary-key-review-split).
U17 (65 nullable INT lookup keys) is planned as an independent follow-up
session; it does not need either U15 review to land first.
Both fixes were needed before the next PostgreSQL bootstrap; the charm
PR alone does not fix wildcard exposure. A proposed
[same-database guard](stages/09-bootstrap.md#09-same-db-guard-stop-two-controllers-sharing-one-database-proposed)
is recorded and not scheduled. The top before the rebase was
`08=950bba743e`; hashes below are historical. 08-delete-locks
is done ([result](stages/08-dbaccessor.md#08-delete-locks-result)):
every PostgreSQL schema change transaction (`Schema.Ensure`,
`DeleteSchema`) first runs the dialect's `BeginSchemaChangeSQL`, which
sets READ COMMITTED and takes a per-database advisory lock (D53). A
model delete takes about 4,400 locks and a create about 3,600, against
a shared table of 8,768 (X42), so they now run one at a time. READ
COMMITTED is a D7 exception: a long SERIALIZABLE `Ensure` exhausted the
predicate lock table under load (X43). Stage 11 records an experiment
to run all transactions at READ COMMITTED. 08-cleanup-tool is done
([result](stages/08-dbaccessor.md#08-cleanup-tool-result)):
`scripts/postgresql-poc/drop-juju-schemas.py` on Stage 1
(`01=bd0f4e7638`, D52) lists and drops PoC controller, model and test
schemas, one transaction per schema. Stages 02–08 were restacked onto
it; earlier 08 hashes in the stage files are historical. On 2026-10-27
the per-test schema teardown was made to
fail a test whose CASCADE drop reaches objects outside its schema (N15)
at `06=e7f3822281`, and the stack restacked. 08-delete is done
([result](stages/08-dbaccessor.md#08-delete-result)): `pgWorker.DeleteDB`
drops a model's schema with RESTRICT (D47), in a READ COMMITTED
transaction, an approved exception to D7 (D47 amendment, X40).
On 2026-10-27 the PostgreSQL test session timeouts (N14) were added at
`06=4615e24467` and the stack restacked.
08-upgrade-selector is done at `08=306db7518f`
([result](stages/08-dbaccessor.md#08-upgrade-selector-result)): the
upgrade worker selects its controller and model DDL from the same
`DBConnectionSource` as dbaccessor (D51). 08-worker is done
at `08=aa09e41411`
([result](stages/08-dbaccessor.md#08-worker-result)): `pgWorker`, manifold
selection from `DBConnectionSource` (D49) and a fatal loss of the
controller schema (D50). 08-tracker is done
at `08=45f3bdf358`
([result](stages/08-dbaccessor.md#08-tracker-result)): D48 tracker
interfaces with `PostgresNamespaces`, and the U14 pool-leak fix, which
also applies to stock 4.1. The D42
runtime-entry gate is met at `08=c5f185e6f6`
([evidence](stages/06-compatibility.md#d42-runtime-entry-gate-run)):
all 13 entry packages pass on both backends; status (48) and removal (47)
failures are all recorded test-side tasks. `domain/schema` still skips its
trigger and schema tests on PostgreSQL (06-schema-skip).
X37/X38 and U11 are done; U11 is cherry-picked from juju/juju#23688,
which is still open. [Stage 5](stages/05-queries.md) keeps the
`domain/secret/state` bare `GROUP BY` sites (X16) found while verifying
U11. [Stage 6](stages/06-test-harness.md) owns the
remaining test repairs and the functional gate. Do not repeat the old
bootstrap-query fixes. Broader portability findings still gate
functionality rather than disappearing from scope.

### PostgreSQL model planner statistics (proposed)

Decide how PostgreSQL-backed models get useful planner statistics by
default. In the [status investigation](investigations/dqlite-ha-write-performance.md#targeted-postgresql-analyze-corrects-the-status-plans),
several small tables had never been analyzed. A schema-scoped `ANALYZE`
corrected the row estimates and stopped both status queries from
triggering JIT without disabling it. The
[normal PoC workload](investigations/dqlite-ha-write-performance.md#normal-postgresql-poc-after-analyze)
also improved with last-login recording enabled.

- Establish when auto-analyze is sufficient. The observed default is
  50 modifications plus 10% of estimated table rows, **per table**, not
  per model. Compare a newly populated small model with a growing and
  a steady-state larger model. Check that hot tables get refreshed as
  expected and whether low-churn or empty join inputs still distort
  plans. Do not choose a default based only on the small benchmark.
- Evaluate a model setup or other lifecycle trigger for the initial
  schema-scoped `ANALYZE`. Compare analyzing at schema creation with
  waiting until initial model data is present; test whether the
  resulting statistics stay useful as the model grows. Measure plan
  estimates and JIT, status latency, setup cost, and impact on writes
  and concurrent model creation under controller HA.
- Consider a controller charm action as an explicit operator fallback
  for existing models or recovery, not a substitute for good defaults.
  Decide ownership and permissions, which schemas an operator may
  target, how to report progress and errors, and how to avoid duplicate
  maintenance across HA controllers.

No automatic trigger, threshold change, or charm action is selected.
Agree on the operational design before implementation.

## Stack workflow

Every stage branch sits on the one below it in the table, in one line
(N4, N8). The current base and checks are in the
[local 4.1 rebuild](#local-41-rebuild-2026-12-04). Prior bases include
`96b6d6f80d`, `d380e5e4fb`, `bd970f693c` and `5259edff43`;
older `a8591fe1b8` tips are tagged `pg-poc-base-a8591fe1b8/*`.
Stage 5 also
carries unchanged cherry-picks of open upstream PRs (D43; listed in
UPSTREAM-FIXES.md). The **top** is the
highest stage branch that exists, currently `pg-poc/09-bootstrap`.

- **New stage**: create its branch from the top
  (`git switch -c pg-poc/NN-<slug> <top>`).
- **Fix that belongs to an earlier stage**:
  1. `git switch pg-poc/NN-<slug>` and commit the fix there.
  2. `git switch <top> && git rebase --update-refs pg-poc/NN-<slug>`. This
     replays the later stages on the fix and moves every branch between.
- Amendments and upstream-base changes: use
  [the exceptional procedures](OPERATIONS.md#exceptional-stack-operations).
  Change the upstream base only when the user asks.
- After a restack, validate the changed layer at the top: compile affected
  packages and run affected tests, including consumers of changed
  fixtures/helpers. Broaden checks for shared code, schema, harness or
  semantic conflict resolutions. Do not repeat unrelated suites or a
  whole-stack build for each test-only layer. Once the planned stack is
  fully integrated/restacked, run the full build and agreed full suite
  once per backend at that final tip. Preserve exact-revision evidence
  and explicit outstanding failures/skips.
- **Push** every stage branch together:

  ```sh
  git push --atomic --force-with-lease origin \
    $(git for-each-ref --format='%(refname:short)' 'refs/heads/pg-poc/*')
  ```

- Commit or stash before switching branches. GoLand re-indexes only the
  files that change, so switching between adjacent stages is cheap.
- To read another stage without switching, use
  `git show pg-poc/NN-<slug>:<path>` or `git diff pg-poc/NN-<slug> -- <path>`.
- `pg-poc/00-base-fixes` holds only fixes for pre-existing problems that
  are unrelated to the PoC. Stage 2 keeps source dependency ordering and
  the mechanical layout move in separate commits, in that order, matching
  the upstream breakout. The move-only commit must preserve its parent's
  patch contents, assembled order and hashes. PostgreSQL generation and
  overrides remain separate on Stage 4.

## Environment and safety

- The default `juju` is Juju 3.6, used to host PostgreSQL. Invoke the PoC
  client explicitly as `$(go env GOPATH)/bin/juju`; build from the code
  tree. A reference snap is not validation of modified dqlite code.
- Pass the hosting controller as a parameter (`PG_HOST_CONTROLLER`), not
  a hardcoded name. Clients share local Juju state: target controller and
  model explicitly, especially for teardown or fault injection.
- Test and cleanup operations must not touch unrelated schemas, models or
  controllers. Confirm destructive targets; never clean up the PG host as
  part of a Juju controller-failure test.
- Read [OPERATIONS.md](OPERATIONS.md) for build/test commands, backend
  proof, timeouts, schema regeneration, tool locations and server limits.
- `go` is a snap. Never redirect its output straight to a file
  (`go test ... > log 2>&1`): AppArmor silently discards it, and the exit
  code is unaffected, so nothing signals the loss. Pipe instead, for example
  `set -o pipefail; go test ... 2>&1 | tee "$LOG"`, and check that the log
  is growing at the first check-in
  ([OPERATIONS.md](OPERATIONS.md#snap-go-output-redirection)).

## Secrets

- Never commit a DB URL or password, in either repository.
- Keep the URL in an environment variable (`JUJU_PG_POC_DB_URL`) or a file
  outside the repositories with mode 0600 (the Stage 1 script writes
  `~/.config/juju-pg-poc/db-url`).
- Scripts print credentials only to stdout or a file the user names.
