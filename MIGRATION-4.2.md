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
| 3. Record | Landings, retargets, landed-to-PoC mapping | in progress | 1 |
| 4. Clean up | Simplify the shared planning documents | in progress | 3 |
| 5. 4.1 review | User decides the target of the two remaining 4.1 PRs | needs the user | 1 |
| 6. Refresh open PRs | Rebase and revalidate the `main` branches | not started | owner coordination |
| 7. PoC rebase | New stack on `main` | not started | decisions 2–4 |
| 8. PostgreSQL tests on 4.2 | PoC harness first, then the independent harness | not started | 7 for the PoC harness; #23907 refresh for the independent one |
| 9. Acceptance | Sweeps, bootstrap and register updates | not started | 7 and 8 |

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

| Branch / PR | Schema change | Evidence | Recommendation |
|---|---|---|---|
| `4.1-install-dependencies` juju/juju#23838 | none | Adds lint and license tools to `go.mod`. That raises application module versions (`google.golang.org/api`, `gax-go`, `flock`) and adds many indirect modules. Conflicts on 4.1 in `go.mod` and `go.sum`; onto `main` also in `Makefile`, where the target now depends on `install-dqlite-dependencies`. | Move to `main`. It changes a released branch's dependencies without fixing a 4.1 defect. |
| `4.1-sqlair-query-pilot` juju/juju#24053 | none | Draft, test-only. Edits the same two files as juju/juju#24054. Merges cleanly with `main` today. | Do not land on 4.1. Close it, or redo it on `main` after #24054 if named bindings are wanted. |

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
| 1 | `4.1-schema-layout` juju/juju#23907 | 6 files | Order and move the schema files `main` added. Answer eight bot suggestions. The same conflicts recur in the independent harness and PoC Stage 2. |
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

- **PoC harness (Stage 6).** Ran full PostgreSQL sweeps on the 4.1 base. It
  becomes usable on 4.2 when the rebase reaches Stage 6, and is the shortest
  route to PostgreSQL testing on this base.
- **Independent harness**
  ([`4.2-postgresql-tests`](upstream/4.2-postgresql-tests/status.md)). The
  one intended for upstream. It is already based on `main` (`28aeff9d70`,
  2026-12-04), so it needs a refresh, not a port. It cannot run the domain
  suite yet: H3b translation, H3c full-schema acceptance and H4 suite
  enablement are incomplete.

Refreshing the independent harness gives seven conflicts: the six from
#23907, plus `go.sum`. Do it after the #23907 refresh.

### 9. Acceptance

- Stage ancestry verified and a full build at the new top.
- Full sweeps on real dqlite and PostgreSQL, with skips recorded.
- Functional bootstrap on both backends.
- Register, stage records and PLAN.md updated with the new revisions.

Until then, describe the new base as unverified. Earlier sweep and bootstrap
results apply only to their recorded 4.1 revisions.

## Open decisions

| # | Decision | Recommendation |
|---|---|---|
| 1 | Targets for #23838 and #24053 | `main` for #23838; close #24053 or redo it on `main`. |
| 2 | Names for the new PoC branches | New prefix `pg-poc-4.2/NN-<stage>`. The existing `pg-poc/*` branches stay as the 4.1 reference for benchmarks and evidence. |
| 3 | Schema layout source for PoC Stage 2 | Use the refreshed #23907 commits, so the PoC, the harness and the PR share one layout. Costs a wait for that refresh. |
| 4 | When the PoC rebase starts | After the #23907 refresh, not after it lands. |
| 5 | Who fixes the export-version drift on `main` | Ask upstream first; it blocks other authors too. |
