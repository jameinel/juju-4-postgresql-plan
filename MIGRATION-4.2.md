# Move to 4.2: plan of action

Coordination plan for moving the remaining upstream work and the PostgreSQL
PoC from 4.1 to 4.2. `main` is the 4.2 branch; upstream has no separate
`4.2` branch. Directed by the user on 2026-12-29.

This file owns the order of work, its gates and its open decisions. It does
not own branch execution records, finding status or PoC stage evidence:
those stay in `upstream/<branch>/status.md`,
[UPSTREAM-FIXES.md](UPSTREAM-FIXES.md) and [stages/](stages/). Retire this
file to `history/` when the last step is complete.

## Outcomes

1. A smaller set of planning documents that describe current state,
   contracts and next actions, with superseded history archived.
2. Every unmerged branch with a schema change targets `main`. Anything still
   aimed at 4.1 has been reviewed by the user and kept there deliberately.
3. A new PoC branch stack based on `main`, with every landed fix taken from
   upstream instead of carried as a PoC copy.
4. PostgreSQL test runs working on the 4.2 base.

## Why schema changes move

Juju 4.1.0 was tagged on 2026-12-15 and released on 2026-12-17. Base schema
files can change only while no supported in-place upgrade depends on them
(`domain/schema/doc.go`). Changes to a released minor line need per-version
patches instead. `main` is `4.2-beta1`, so its base files can still change.

## Steps

| Step | Work | State | Gate to start |
|---|---|---|---|
| 1. Review | Refresh PRs, CI, landed work and conflicts | done 2026-12-29 | none |
| 2. Plan | This document | done 2026-12-29 | 1 |
| 3. Record | Landings, retargets, landed-to-PoC mapping | done 2026-12-29 | 1 |
| 4. Clean up | Simplify the shared planning documents | done 2026-12-29 | 3 |
| 5. 4.1 review | User decides the target of the two remaining 4.1 PRs | #23838 decided; #24053 needs the user | 1 |
| 6. Refresh open PRs | Rebase and revalidate the `main` branches | #23907 rebased and validated locally, not pushed; others not started | owner coordination |
| 7. PoC rebase | New stack on `main` | Stages 0–7 built and tested on SQLite; 8–9 to do | |
| 8. PostgreSQL tests on 4.2 | PoC harness first, then the independent harness | PoC harness runs on 4.2; first full sweep not complete | 7 for the PoC harness; #23907 refresh for the independent one |
| 9. Acceptance | Sweeps, bootstrap and register updates | not started | 7 and 8 |
| dqlite track | Stop followers rereading the schema on every commit | in review | independent of 5–9 |

Commit the planning repository at the end of each step. Pushing it, pushing
code branches and changing anything on GitHub each need separate approval.

### 3. Record the refreshed state

- Move juju/juju#23806 and juju/juju#23807 to landed.
- Record juju/juju#23688 as closed and replaced by juju/juju#24161.
- Record the completed retargets of juju/juju#23723, #23724 and #23766.
- Record which landed fixes the PoC base lacks (step 7).

### 4. Clean up the documents

- Reduce PLAN.md and UPSTREAM-PLAN.md to current state, contracts and next
  actions. Move dated snapshots and superseded rebuild records to `history/`.
- Replace 4.1 base wording with 4.2 / `main` where the work has moved. Keep
  4.1 wording in historical evidence.
- Keep `upstream/4.1-*` directory names: record paths are stable.
- Preserve the root-cause acceptance contract, merge holds, reservations and
  incomplete QA.
- Large stage records (6, 9 and 10) are a second pass. They hold evidence
  that step 7 cites, so split them after the rebase, not during it.

### 5. Review what still targets 4.1

| Branch / PR | Schema change | Evidence | Outcome |
|---|---|---|---|
| `4.1-install-dependencies` juju/juju#23838 | none | Adds lint and license tools to `go.mod`. That raises application module versions (`google.golang.org/api`, `gax-go`, `flock`) and adds many indirect modules. Conflicts on 4.1 in `go.mod` and `go.sum`. | **Stays on 4.1** (user, 2026-12-29). When 4.1 merges into `main`, its `Makefile` conflicts: the target there depends on `install-dqlite-dependencies`. |
| `4.1-sqlair-query-pilot` juju/juju#24053 | none | Draft, test-only. Rewrites two inserts and one lookup in the `domain/unitstate/state` tests with SQLair named bindings, to compare readability with numbered placeholders. It is not a preview of the SQLair patches: it uses the same SQLair version as 4.1 and `main`. juju/juju#24054 already numbers the same three queries. | **Open.** Close it (recommended), or redo it on `main` after #24054 if named bindings are wanted in fixtures. |

Schema-free work without a PR, for the same decision when it is prepared:

| Task | Recommendation |
|---|---|
| [`4.1-secret-latest-revision`](upstream/4.1-secret-latest-revision/status.md) (U19) | `main`. The defect is latent on dqlite, and it follows juju/juju#24161. |
| [`4.1-dummy-load-charm`](upstream/4.1-dummy-load-charm/status.md) | Either branch; it is a test charm. Its record says 4.1. |
| [`dqlite-returning-errors`](upstream/dqlite-returning-errors/status.md) | Blocked on SQLair. Choose when unblocked. |

### 6. Refresh the `main` branches

Order matters where branches share schema files.

| Order | Branch / PR | Conflicts with `main` | Work |
|---|---|---|---|
| 1 | `4.1-schema-layout` juju/juju#23907 | none at local `c4dc482eb9` | Rebased and validated 2026-12-29. Push it (needs approval) and answer eight bot suggestions. The independent harness and PoC Stage 2 take their layout from it. |
| 2 | `4.2-raw-sql-placeholders` juju/juju#24054 | 7 files | Answer gfouillet's seven comments, then rebase. |
| 3 | `4.2-crossmodel-secret-revisions` juju/juju#24161 | none | Evaluate the `offer_connection_uuid` finding. |
| 4 | `4.1-application-exposure-scope` juju/juju#23723 | none | Repeat QA at the rebased head. |
| 5 | `4.1-lookup-key-not-null` juju/juju#23724 | none | Migration QA; combine the key guards when it meets #23723. |
| 6 | `4.1-storage-filesystem-attachment-row` juju/juju#23766 | none | Merge hold stays until sharing, reattachment, recovery and migration are verified. |

If #23907 lands first, the schema files in 3–6 move and those branches need
a rebase. If they land first, #23907 absorbs their changes. Agree the order
with the reviewers rather than rebasing all of them repeatedly.

**Shared CI blocker.** The export-version sync check fails on #24161 and
#23766 because `main` lists `4.0.12` while the 4.0 branch lists `4.0.18`.
The branches did not cause this. No open PR fixing it was found on
2026-12-29. The fix is a small separate change on `main`: copy the `v4_0_18`
types, regenerate the export transforms and implement any new deltas.

### 7. Rebase the PoC onto `main`

Old base `fe1be69516` (4.1, 2026-12-04); proposed base `a6056f4a69`
(`main`, 2026-12-18), 791 commits ahead. Refresh the pin when the work
starts. Follow [UPSTREAM-INTEGRATION.md](UPSTREAM-INTEGRATION.md).

1. Tag all ten stage tips as `pg-poc-before-4.2/NN-<stage>`.
2. Create the new branches and rebase one stage at a time from the bottom.
   Build each stage before starting the next.
3. Apply the commit dispositions below. Take `main` for landed fixes.
4. Regenerate the PostgreSQL DDL from the combined source at Stage 4.
   Do not resolve generated files by choosing a side.
5. Move PoC changes made to the 4.1 export and import code into the 4.1 to
   4.2 transforms. The released 4.1 export format must not change.

Conflicting files when each stage tip is merged into `main` (cumulative):

| Stage | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 |
|---|---|---|---|---|---|---|---|---|---|---|
| Files | 0 | 0 | 10 | 19 | 26 | 34 | 36 | 49 | 57 | 58 |

The largest single increase is Stage 7 (13 files: `agent/`, bootstrap,
controller config and generated mocks). Stage 2 is next in difficulty: new
OpenFGA, user-macaroon, charm-scriptlet and generation SQL must be placed in
dependency order.

#### The new stack

Built on `main` at `a6056f4a692f`, in `.worktrees/postgresql-poc`. Local
only; nothing is pushed. The old tips are tagged
`pg-poc-before-4.2/NN-<stage>`. Recorded 2026-12-29.

| Stage | Tip of `pg-poc-4.2/NN-<stage>` | Checked on 4.2 |
|---|---|---|
| 00-base-fixes | `812fd31271` | with Stage 3 |
| 01-provision | `9d6d32d525` | with Stage 3 |
| 02-schema-move | `d13bafb278` | with Stage 3; layout is #23907's |
| 03-driver | `bbb0828d91` | 247 SQLite packages; driver suite on PostgreSQL with `-race` |
| 04-schemagen | `e25bf99559` | Schema suites on PostgreSQL with `-race`; controller has 101 tables, 20 views and 94 indexes, as on SQLite |
| 05-queries | `0af05c719d` | 244 SQLite packages, before its last commit; regeneration leaves no diff |
| 06-test-harness | `9943bf1411` | 253 SQLite packages; six small packages on PostgreSQL |
| 07-config | `b04116a079` | 23 affected SQLite packages |

Not run on any of these: real dqlite, the full linter, the PostgreSQL schema
suites after Stage 4, and a complete PostgreSQL domain sweep.

Changes from the disposition table below, found while building:

- Stage 5 carries squashes of #24161 at `568fa639fe` and #23723 at
  `9f8fe0ac5a`. Refresh them when those PRs change.
- Stage 6 also drops `606e39fced`, `cfe911a7f0`, `7d742a3669`, `2d54ebd078`,
  `1989363fac` and three nullable-Boolean tests (machine, provisioner and
  status), because `main` covers or removed each of them.
- `9943bf1411` ports trigger and aggregate fixtures that `main` added.
- The placeholder checker from #24054 does not see SQL held in struct fields.
  Search for those by hand.

#### The controller moved on `main`

Conflict counts understate Stages 7–9. The PoC wires its database backend
into the controller, and `main` has restructured the controller:

| Area | 4.1 and the PoC | `main` |
|---|---|---|
| Binary with the database workers | `cmd/jujuagentd` | `cmd/jujud`. `cmd/jujuagentd` is only the machine agent, and a boundary test guards the split. |
| Bootstrap and safe mode | `cmd/jujuagentd/agent/{bootstrap,safemode}.go` | `cmd/jujud/agent/`; the old files are gone |
| Controller settings at startup | `agent.conf` | `runtime.conf`, defined in `internal/controllerruntimeconfig` |
| Delivery | agent binary | controller snap, built from `snaps/jujud` |
| dqlite library | bundled static build in `_deps` | host `libdqlite` package; the snap bundles its own |

Consequences:

- Port the wiring to `cmd/jujud`; do not resolve the conflicts inside
  `cmd/jujuagentd`. That covers the backend selection at bootstrap, the
  connection source for the database accessor, the pool-config worker and
  safe mode.
- Move the PostgreSQL connection settings (backend, URL, CA certificate) from
  `agent.conf` to `runtime.conf`. The URL can contain a password; treat it
  like the other sensitive fields there. Done in Stage 7.
- Controller HA uses `juju add-unit` on the controller application, as it has
  since 4.0. The `EnableHA` facade call returning "not supported" is expected.
  On `main`, though, scale-out does not work yet for the snap controller:
  `tests/suites/controller/enable_ha.sh` marks it as a known failure until
  JUJU-9740. juju/juju#24168 and juju/juju-controller#159 prepare it and were
  both open on 2026-12-29. HA work on 4.2 (Stage 10) waits for that; the 4.1
  stack can still run HA. See
  [Stage 10](stages/10-ha.md#joining-on-42-main).
- Bootstrapping a local build needs a controller snap: `juju bootstrap
  --build-snap`, or `make jujud-snap-build` and `--controller-snap-path`.
  Building the first one needs `snapcraft`, which is not installed on this
  host.

#### Commit dispositions

Every landed fix is in `main`. These are the ones the PoC base lacks, plus
PoC copies of fixes still in review.

| PoC commits | Upstream | Disposition |
|---|---|---|
| `e036717ca3` provisioner retry | juju/juju#24084 landed | Drop; patch-equivalent. |
| `c2b0cf427a` removal lifecycle tests | juju/juju#24052 landed | Drop; patch-equivalent. |
| `ce7b39baf9` `IIF` | juju/juju#23751 landed | Drop. No `IIF` remains in `domain/` on `main`. |
| `793e40176b`, `34293fd542` grouped columns | juju/juju#23784 landed | Take `main`. The PoC version keeps one CA certificate and drops clouds without one; `main` keeps them all. |
| `0335afffa8` controller upgrader | juju/juju#23806 landed | Drop; patch-equivalent. `main` has further changes. |
| `718c023fb1` SSH host keys | juju/juju#23807 landed | Take `main`; keep only the numbered placeholder. |
| `52af6e005e`, `ca4dddd39f`, `9d85025ca3`, `d11f231307` nullable Booleans | juju/juju#23759 landed | Drop the first three, which are patch-equivalent. `main` has no casts left, so keep only the fourth's positive dqlite regression test, which `main` lacks. |
| `cfe911a7f0` lease fixtures | juju/juju#23884 landed | Take `main`; keep only what PostgreSQL still needs. |
| `d6233d7980` operation sizes | juju/juju#23693 landed | Drop; only whitespace differs. |
| `adad3130d5` ingress order | juju/juju#23805 landed | Take `main`; keep the explicit projection only if PostgreSQL needs it. |
| `0fe0098388`, `655fc60444` raw placeholders | juju/juju#24054 open | Replace with the PR version. |
| `d259457c3d` cross-model secret revisions | juju/juju#24161 open | Replace with the PR version. |
| `bbf6759f29`, `a319d65c40`, `396392f5d4` exposure | juju/juju#23723 open | Replace with the PR version. |
| `b9afb66f0a`, `b1bac654a1`, `61392743ee` schema order and layout | juju/juju#23907 open | Decision 3. |
| `f11ba1f48f` filesystem attachment | juju/juju#23766 on hold | Keep the PoC version. |
| `3c70549d9a`, `e72fce05f2`, `afc8133093` latest revision | U19, no PR | Keep. |
| `5c692aa155` pending charm order | no PR | Keep; move its import delta to the 4.2 transform. |
| `25335e4cb2` ignored constraint errors | no PR | Keep. `main` still has all four sites. |
| `2e59ba00fe` gofmt-clean triggers | no PR | Keep the generator change and regenerate. `main`'s trigger files still fail `gofmt`. |
| `d3fc8b6d1a` wrapped cancellation | no PR | Keep. `main` still discards the error chain in `internal/changestream/stream`. |

juju/juju#23683, #23710 and #23769 were already in the PoC base but had never
been compared. A static comparison on 2026-12-29 found the landed schema in
both PoC dialects and no competing PoC version:

- #23683: `v_model_config` matches. `7d742a3669` now adds only a regression
  test; keep it if `main`'s tests do not cover the same case.
- #23710: `charm_container_mount` and `charm_manifest_base` match.
- #23769: `unit_state_relation.key` is an integer in both dialects.
  `8e97563318` only makes the type check run on PostgreSQL; keep it.

### 8. PostgreSQL tests on 4.2

Two harnesses serve different purposes:

- **PoC harness (Stage 6).** Ran full PostgreSQL sweeps on the 4.1 base, and
  runs on 4.2 at `9943bf1411`. An unreachable URL fails with connection
  refused, so the tests do select PostgreSQL. `domain/lease/state`,
  `domain/sequence/state`, `domain/schema/testing`, `domain/macaroon/state`
  and `internal/database/postgresql` with its `testing` package pass. The
  full domain sweep is the next result to record.
- **Independent harness**
  ([`4.2-postgresql-tests`](upstream/4.2-postgresql-tests/status.md)). The
  one intended for upstream. It is already based on `main` (`28aeff9d70`,
  2026-12-04), so it needs a refresh, not a port. It cannot run the domain
  suite yet: H3b translation, H3c full-schema acceptance and H4 suite
  enablement are incomplete.

The dqlite side of testing works on `main` on this host. On 2026-12-29,
`TestStateSuite/TestClaimLeaseSuccessAndLeaseQueries` in
`domain/lease/state` passed with `-race` at `a6056f4a69`, linked to the
host's libdqlite 1.18.8. That is one test, not a suite result.

Refreshing the independent harness gives seven conflicts: the six from
#23907, plus `go.sum`. Do it after the #23907 refresh.

### 9. Acceptance

- Stage ancestry verified and a full build at the new top.
- Full sweeps on real dqlite and PostgreSQL, with skips recorded.
- Functional bootstrap on both backends, from a locally built controller
  snap.
- Register, stage records and PLAN.md updated with the new revisions.

Until then, describe the new base as unverified. Earlier sweep and bootstrap
results apply only to their recorded 4.1 revisions.

### dqlite track: follower schema rereads

On every commit, each dqlite follower opens a new SQLite connection to apply
the transaction. Opening it runs `PRAGMA synchronous=OFF`, which makes SQLite
read and parse the whole schema, on the Raft loop. The cost grows with the
schema, so Juju's model databases make HA writes slow. The source is
`~/dev/go/src/github.com/canonical/dqlite`; the
[branch record](upstream/dqlite-follower-apply/status.md) owns the work.

A patch exists: canonical/dqlite#940 (`follower-apply`, `04e4416d71`) applies
follower transactions directly to the VFS and opens a connection only to
create or checkpoint a database. It is based on the current dqlite `main`. In
an exploratory three-voter test, reads went from about 9/s to 32/s and capped
writes from about 9/s to 16/s
([evidence](BENCHMARKS.md#follower-apply-patch-4x4-ha-aba-2026-12-18)).

| Order | Work | State |
|---|---|---|
| 1 | Explain the SIGSEGV in a one-voter run of the patched agent (2026-12-19 UTC) | Open. No traceback was captured, and one repeat did not crash. BENCHMARKS.md requires an explanation before recommending the patch. The PR description does not mention it. |
| 2 | Clear CI on #940 | Rerun the failed job. The failure is not from this patch: `raft-uv-integration-test` compiles none of the changed files. Both runs of the PR failed at the same assertion (`test_uv_append.c:193`), once with GCC and once with clang. |
| 3 | Human review of #940 | None yet, and no reviewer requested. canonical/dqlite#938 also edits `src/vfs.c`, but merges cleanly with it. |
| 4 | dqlite release | Needed for Juju `main`: `make install-dqlite-dependencies` requires the PPA package version to match the snap's pin. The latest release is v1.18.8. |
| 5 | Raise the pin in Juju `main` | `snaps/jujud/snapcraft.yaml` and `rockcraft.yaml`. |
| 6 | Decide whether 4.1 takes it too | Decision 7. The pins are `scripts/dqlite/scripts/env.sh` and `snap/snapcraft.yaml`. No Juju schema change is involved. |

canonical/dqlite#941 is a separate defect: a rollback rejected during a
checkpoint leaves the write transaction open. It predates #940. The rollback
errors were logged shortly before the crash, but no link is established. It
needs an agreed contract before a patch; see
[UPSTREAM-CANDIDATES.md](UPSTREAM-CANDIDATES.md#dqlite-rollback-during-checkpoint-2026-12-19).

The PostgreSQL PoC does not depend on this track. HA comparisons between
dqlite and PostgreSQL do: record whether the dqlite side includes the patch.

## Decisions

| # | Decision | Outcome or recommendation |
|---|---|---|
| 1 | Targets for #23838 and #24053 | **#23838 decided 2026-12-29:** stays on 4.1. #24053 is open; close it (recommended) or redo it on `main`. |
| 2 | Names for the new PoC branches | **Decided 2026-12-29:** new prefix `pg-poc-4.2/NN-<stage>`. The existing `pg-poc/*` branches stay as the 4.1 reference for benchmarks and evidence. |
| 3 | Schema layout source for PoC Stage 2 | **Decided 2026-12-29:** the refreshed #23907 commits, so the PoC, the harness and the PR share one layout. |
| 4 | When the PoC rebase starts | **Decided 2026-12-29:** after a local refresh of #23907, without waiting for it to land. |
| 5 | Who fixes the export-version drift on `main` | Ask upstream first; it blocks other authors too. |
| 6 | Installing `snapcraft` on this host | Install it before live QA starts. The PoC bootstrap and the outstanding QA of the `main` PRs both need a local controller snap. |
| 7 | Whether 4.1 takes the dqlite follower fix | Decide after it has landed, been released and run on `main`. HA write speed on 4.1 is the reason to take it; the unexplained crash is the reason to wait. |
