# Juju 4 on PostgreSQL: proof-of-concept plan

Status on 2026-12-30: **the PoC works on Juju 4.2 (`main`) with a single
controller.** Full test sweeps pass on both backends, and controllers
bootstrapped on PostgreSQL and on dqlite both passed the scoped D54 scenario.
Performance, HA and migration have not been tested on 4.2; those results are
from 4.1.
[MIGRATION-4.2.md](MIGRATION-4.2.md) owns the order of the move to 4.2,
its gates and its open decisions.

Read [AGENTS.md](AGENTS.md) for shared direction and document ownership.
For PoC sessions, read this file and the named stage or task's references.
For upstream-only work, start at [UPSTREAM-PLAN.md](UPSTREAM-PLAN.md) and use
the target repository's guidance instead; this file's session, environment
and validation instructions do not apply there. Current instructions
supersede handoffs, and open choices are not instructions.

The previous version of this file, with its rebuild and sweep records, is in
[history/poc-plan-2026-12-29.md](history/poc-plan-2026-12-29.md).

## Goal and scope

This proof of concept has four outcomes:

1. A functioning PostgreSQL-backed controller suitable for benchmarking
   and comparative testing.
2. SQL portability findings that expose accidental dqlite dependencies
   and incomplete architectural assumptions.
3. Concrete, independently reviewable fixes for upstream Juju.
4. A Juju 4.2-based branch that can run the domain test suite against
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
needs agreement. So is test-suite performance work for the regression branch.
[Stage 11](stages/11-future-work.md) lists deferred work.

### PostgreSQL SQL-regression branch

Outcome 4 is a separate 4.2-based branch, not the PoC stack. It contains only
the infrastructure needed to run tests against PostgreSQL, selected by
environment variable. It must not include the PoC runtime or pending
independent SQL/schema fixes. It covers the SQL-owning infrastructure and
worker packages outside `./domain/...` that N16 identifies, because a
domain-only run leaves coverage gaps.

The eventual PR check must take **under 30 minutes**, preferably **under 15
minutes**, including database setup, compilation and cleanup on documented
hardware. This is a desired end state, not an available check or an
acceptance requirement for each upstream breakout.

The [integration plan](upstream/4.1-postgresql-tests/integration-plan.md) owns
the design and landing gates. The
[branch record](upstream/4.2-postgresql-tests/status.md) owns progress. The
[empty-collection fix](upstream/sqlair-empty-in/status.md) belongs in Juju
callers, as a separate enablement commit (H3.1).

### Shared SQL/schema fixes versus PostgreSQL support

The PoC's PostgreSQL runtime, driver, generated DDL and harness stay in the
PoC. Upstream breakouts deliver SQL/schema correctness on SQLite and real
dqlite under
[the upstream acceptance contract](UPSTREAM-PLAN.md#purpose-and-sqlschema-acceptance)
(D55), with no PostgreSQL-specific SQL. Their target branch follows the
[targeting rule](UPSTREAM-PLAN.md#target-branch).

- Determine the intended domain type and query semantics before choosing a
  fix. Correct a wrong declaration or SQL construct rather than making Go
  bind or scan it. Keep genuine legacy/API conversions at compatibility
  boundaries.
- A PoC workaround or PostgreSQL pass is evidence. It does not prove that the
  shared root cause is fixed, and it does not mandate an upstream design.
- Do not change correctly modeled text, such as U3's full unsigned node IDs,
  to signed integers because Go uses a numeric type.
- Do not silently rewrite the PoC to mirror a revised upstream design. Use
  the [integration procedure](UPSTREAM-INTEGRATION.md). Ask when a task's
  approach conflicts with the root-cause goal.

## Milestones

| Milestone | Completion | Main stages |
|---|---|---|
| Runtime integrated | Bootstrap and namespace/worker lifecycle work; required compatibility checks pass. | 5–8 |
| Functional single controller | End-to-end lifecycle passes on PoC dqlite and PostgreSQL, including the dedicated cross-model secrets fix (D40). | 5-CMR, 6, 9 |
| First comparison | Run the agreed workload on stock upstream, PoC dqlite and PoC PostgreSQL; record correctness and performance evidence. | 9, [comparison contract](BENCHMARKS.md) |
| Juju controller HA | Three Juju controllers share one writable PostgreSQL primary; controller loss/rejoin preserves operation. | 10 |

The first comparison precedes HA (D39). Read-replica routing and PostgreSQL
primary failover are not part of Stage 10. [Model migration between dqlite
and PostgreSQL](stages/11-future-work.md#11-model-migration) remains deferred
(D40). The proposal reuses Juju's versioned export and target-side importer;
it does not convert a controller in place. Shared fixes must still preserve
upstream import/export compatibility.

Portability findings and upstream fixes are continuing deliverables, not a
final stage. Record unfixed findings as well as fixes. D42 defines the Stage 8
entry gate separately from functional acceptance. Benchmark workloads and
unresolved worker contracts need approval before their tasks begin.

## Status

Two stacks exist, both on `origin`. The first is based on 4.1 at `fe1be69516`
(2026-12-04). The new one, `pg-poc-4.2/NN-<stage>`, is based on `main` at
`a6056f4a692f` (2026-12-18) and covers Stages 0–9;
[MIGRATION-4.2.md](MIGRATION-4.2.md#the-new-stack) has its tips and checks.
New PoC work goes on the 4.2 stack.

| # | Stage | 4.1 branch and tip | State |
|---|---|---|---|
| 00 | [Base fixes](stages/00-base-fixes.md) | `pg-poc/00-base-fixes` `e036717ca3` | On 4.2: only the trigger generator fix; the provisioner fix landed upstream |
| 01 | [PostgreSQL provisioning script](stages/01-provision.md) | `pg-poc/01-provision` `77d5670acc` | On 4.2; includes the D52 cleanup tool |
| 02 | [Source ordering and schema layout](stages/02-schema-move.md) | `pg-poc/02-schema-move` `61392743ee` | On 4.2, using juju/juju#23907's commits |
| 03 | [PG driver, positional bindings, errors](stages/03-driver.md) | `pg-poc/03-driver` `628736da72` | On 4.2; pins a SQLair fork until canonical/sqlair#195 lands |
| 04 | [PG schema generation](stages/04-schemagen.md) | `pg-poc/04-schemagen` `79dc13d177` | On 4.2, with regenerated DDL |
| 05 | [Query portability fixes](stages/05-queries.md) | `pg-poc/05-queries` `d3fc8b6d1a` | On 4.2; copies of landed fixes dropped |
| 06 | [PG test harness](stages/06-test-harness.md) | `pg-poc/06-test-harness` `351d77ee20` | On 4.2; full sweeps run on both backends; coverage gaps listed below |
| 07 | [`db-backend` / `db-url` config plumbing](stages/07-config.md) | `pg-poc/07-config` `e9edbd9767` | On 4.2, moved to `runtime.conf` |
| 08 | [PG dbaccessor worker and bootstrap](stages/08-dbaccessor.md) | `pg-poc/08-dbaccessor` `fc5185b55a` | On 4.2, moved to `cmd/jujud`; known gaps in the stage record |
| 09 | [Single-controller functionality and comparison](stages/09-bootstrap.md) | `pg-poc/09-bootstrap` `8458846083` | On 4.1: D54 passed on both backends; benchmarks complete through 16 models; migration into PostgreSQL and cross-controller status are open. On 4.2: bootstrap and D54 passed on both backends; no benchmarks |
| 10 | [Juju controller HA, shared PG primary](stages/10-ha.md) | none | Three-node pilots and exploratory comparisons done on 4.1; acceptance open. On 4.2 it waits for upstream scale-out support (JUJU-9740) |
| 11 | [Future work](stages/11-future-work.md) | n/a | Not planned |

All 4.1 tips match `origin` except Stage 9, which is one local commit ahead.
`pg-poc/experiment-db-pool` is a separate experiment, not a stage.

What has been verified, and where:

| Evidence | Revision |
|---|---|
| **4.2:** full sweeps on both backends (362 packages, no failures) | [`09=90f89f0c7c`](stages/06-test-harness.md#on-42) (2026-12-30) |
| **4.2:** single-controller bootstrap and scoped D54 scenario on both backends | [`09=0361fde892`](stages/09-bootstrap.md#results-2026-12-30) (2026-12-30), which adds only a snap version fix |
| 4.1: full sweeps on both backends (142 packages) and PostgreSQL bootstrap | `09=51a23ec847` (2026-12-05) |
| 4.1: scoped [D54 scenario](stages/09-bootstrap.md#postgresql-d54-continuation-2026-12-05) on both backends, in separate runs | `09=51a23ec847` (2026-12-05) |
| 4.1: affected-package tests, benchmarks and three-controller pilots | `25819a65ce`, `e61b01df84` |

The current 4.1 tips have had no full sweep.

Two cross-controller results from 2026-12-05 are
[still open](stages/09-bootstrap.md#dqlite-d54-and-cross-controller-continuation-2026-12-05):
migrating a model from dqlite into PostgreSQL failed on a SQLite `PRAGMA` in
the model importer, and a dqlite offer reported no active connections although
its PostgreSQL consumers were healthy. A different model migrated in the
reverse direction. The [4.2 proposal](stages/11-future-work.md#11-model-migration)
separates parent-first inserts from the `allocate_public_ip` upstream
candidate and calls for a round trip of the same model.

### Next

1. **Refresh the regression branch** on the refreshed layout PR
   (migration step 8).
2. **Close or record the coverage gaps:** skipped tests, the three import
   packages (D40), `domain/recovery/state`, and trigger and schema tests on
   PostgreSQL (06-schema-skip).
3. **Agree the formal comparison:** workload, scale, repetitions and
   thresholds in [BENCHMARKS.md](BENCHMARKS.md). The exploratory runs do not
   establish it, and none has been run on 4.2.
4. **HA acceptance** ([Stage 10](stages/10-ha.md)), including live validation
   of the per-model pool limit. On 4.2 this waits for upstream scale-out
   support.

Long term, the database should come from a
[relation on the controller charm](stages/11-future-work.md#11-controller-relation),
which should also own its cleanup.

Deferred: [PostgreSQL controller startup](investigations/postgresql-controller-startup.md)
after a failed HA join.

### Workarounds still carried

Keep these through the rebase until the named condition is met.

| Workaround | Remove when |
|---|---|
| Driver rewrite of empty `IN ()` / `NOT IN ()` | Juju's callers handle empty collections (H3.1) |
| SQLair fork pin in `go.mod` | canonical/sqlair#195 lands and is released |
| Keymanager insert followed by lookup | SQLair reports SQLite iteration errors |
| Seven PostgreSQL schema overrides, including `allocate_public_ip` | Each source declaration can change. `allocate_public_ip` cannot become `BOOLEAN` in a SQLite `STRICT` table, so its override stays |
| PoC copies of unlanded upstream fixes | The [disposition table](MIGRATION-4.2.md#commit-dispositions) says so |

## Context map

| Read | When |
|---|---|
| This file + named [stage](stages/) | Every session; current task, branch and stop conditions. |
| [MIGRATION-4.2.md](MIGRATION-4.2.md) | Any work on the move to 4.2: order, commit dispositions, open decisions. |
| [OPERATIONS.md](OPERATIONS.md) | Building, testing, regenerating or operating the PoC. |
| [DECISIONS.md](DECISIONS.md) | Only cited D*/N* entries; before proposing a change to them. |
| [DIALECT.md](DIALECT.md) | Relevant X* entries when changing SQL or diagnosing backend differences. |
| [UPSTREAM-INTEGRATION.md](UPSTREAM-INTEGRATION.md) | Bringing landed fixes into the PoC. |
| [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md) | Findings, provenance, upstream and PoC reconciliation status. |
| [UPSTREAM-PLAN.md](UPSTREAM-PLAN.md) + linked branch record | Upstream dashboard, reservations and branch-owned tasks. |
| [UPSTREAM-CANDIDATES.md](UPSTREAM-CANDIDATES.md) | Findings that are not yet scoped as tasks. |
| [Stage 6 detail](stages/06-compatibility.md) | Selected compatibility task or validation run. |
| [BENCHMARKS.md](BENCHMARKS.md) | Designing or executing comparisons. |
| [ANALYSIS.md](ANALYSIS.md), [history/](history/), [handoffs/](handoffs/) | Rationale or historical evidence, when a task cites a section. |

## Repositories

Open `~/dev/go/src/github.com/juju/juju` as the workspace. PoC sessions
work in its `.worktrees/postgresql-poc` checkout (`origin=jameinel/juju`).
Keep PoC work in one tree. Dedicated worktrees are allowed for
upstream-only review branches (N11) and for Stage 6 test-repair workers
(N18), not extra PoC trees. Plans live in `.worktrees/planning`
(`origin=jameinel/juju-4-postgresql-plan`, branch `main`); grant session
access if needed. Never commit plan documents to the code repository.

dqlite work uses `~/dev/go/src/github.com/canonical/dqlite`; see the
[dqlite track](MIGRATION-4.2.md#dqlite-track-follower-schema-rereads).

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
5. Keep one PoC implementation/restack stream. Upstream-only fixes (N11) and
   Stage 6 test-repair workers (N18) may run concurrently in their own
   worktrees; do not switch or restack another owner's tree. Concurrent
   PostgreSQL test runs may share the server while their `-p` values sum to
   at most 8; bootstrap, benchmarks, stress and full sweeps need it alone
   (N19). Run multiple packages from one `go test` invocation with `-p 4` to
   `-p 8` ([OPERATIONS.md](OPERATIONS.md#postgresql-test-runs)). Bound every
   run and check its progress at least every two minutes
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
   `portability` changes in the stage's findings, and register independently
   useful upstream candidates. A portability classification does not exclude
   a shared SQL improvement from upstream, or make PostgreSQL-only support
   appropriate there. Record every SQLite/PostgreSQL difference, handled or
   not, in DIALECT.md, including driver workarounds.
7. Before ending an implementation session:
   - Update the task's status, blockers and revision-specific evidence in its
     stage. The coordinator updates this file's summary table. Fold handoffs
     into current documents; history must not be the only place the next task
     is defined.
   - Keep useful exploration history in a linked reference, not the next
     task's mandatory context. Avoid duplicating commit inventories.
   - Commit only assigned planning files under AGENTS.md's shared Git rules.
     Push approved commits under the publication and stack workflows.
     Documentation and design sessions do not restack code.

## Synchronizing upstream and PoC work

Upstream workers record discoveries, revisions and reconciliation obligations
in their branch's `status.md`, without updating this plan. The coordinator
updates this plan only when upstream work changes PoC priorities,
dependencies, milestone gates or integration obligations.

An upstream landing is not PoC integration. The integration owner follows
[UPSTREAM-INTEGRATION.md](UPSTREAM-INTEGRATION.md), updates the affected stage
and the finding register, then reports what to reflect here.

## Stack workflow

Every stage branch sits on the one below it in the table, in one line
(N4, N8). The **top** is the highest stage branch that exists. The commands
below use `pg-poc/`; the 4.2 stack uses `pg-poc-4.2/`
([decision 2](MIGRATION-4.2.md#decisions)). Do not rewrite `pg-poc/*` onto
4.2: it stays as the 4.1 reference for recorded evidence.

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
  packages and run affected tests, including consumers of changed fixtures
  and helpers. Broaden checks for shared code, schema, harness or semantic
  conflict resolutions. Do not repeat unrelated suites for each layer. Once
  the planned stack is fully integrated, run the full build and agreed full
  suite once per backend at that final tip. Preserve exact-revision evidence
  and explicit outstanding failures and skips.
- **Push** every stage branch together, after approval. The pattern excludes
  experiment branches:

  ```sh
  git push --atomic --force-with-lease origin \
    $(git for-each-ref --format='%(refname:short)' 'refs/heads/pg-poc/[0-9]*')
  ```

- Commit or stash before switching branches.
- To read another stage without switching, use
  `git show pg-poc/NN-<slug>:<path>` or `git diff pg-poc/NN-<slug> -- <path>`.
- Stage 0 holds only fixes for pre-existing problems unrelated to the PoC.
  Stage 2 keeps source dependency ordering and the mechanical layout move in
  separate commits, in that order. The move-only commit must preserve its
  parent's patch contents, assembled order and hashes. PostgreSQL generation
  and overrides stay on Stage 4.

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
