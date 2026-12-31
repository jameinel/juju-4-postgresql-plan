# 4.1-secret-latest-revision

[Shared direction](../../AGENTS.md) | [Upstream dashboard](../../UPSTREAM-PLAN.md) | [Validation](../../.github/skills/upstream-breakout/references/validation.md)

## Current state and next actions

Observed 2026-12-30. Published with the user's approval as
[juju/juju#24181](https://github.com/juju/juju/pull/24181), ready for review.
Its head, base, title and body were verified; it was mergeable with CI
pending.

- Owner: session `e1a9f932-9fea-41ef-85dd-999226721f89` (user-directed).
- Branch: `4.2-secret-latest-revision`, targeting `main`. This record keeps
  its older `4.1-` path.
- Worktree: `.worktrees/4.2-secret-latest-revision` in the Juju checkout.
- Base: `a6056f4a692fe1b51e7559741cb4a49fe32ff2a1` (`upstream/main`,
  unchanged when re-fetched after validation).
- Head: `5fb36edfc3b5ded4bbbf0a5015751bf0042bd00a`, pushed 2026-12-30 with the
  user's approval. Earlier published heads: `a198b998b2` (first), then
  `d8ff03b2f0` (one owner selection in the listing).
- PR description: [pr.md](pr.md), title
  `fix(secret): select the latest revision explicitly`.
- Blockers: none. The user waived the wait for juju/juju#24161, which edits
  neither production file.

Next actions:

1. The local review in
   [`../4.2-secret-latest-revision/feedback.md`](../4.2-secret-latest-revision/feedback.md)
   is addressed, and the user approved publishing the revised `pr.md` as the
   PR body on 2026-12-30:
   - S1 (two parallel owner lists in `listCharmSecrets`, dynamic SQL): fixed.
     `5fb36edfc3` uses static queries: two for the listing and four for expiry
     changes. At the user's request, `pr.md` presents this as a trade-off
     against one dynamically built query, so reviewers may prefer the latter.
   - S2 (one owner per secret): no SQL change. Every writer found creates one
     owner, and `getSecretBySecretID` already rejects several rows. `pr.md`
     now states the assumption.
   - Text: `pr.md` says the ID order was only observed, and quotes `"$uri"`.
2. The U19 reservation in `UPSTREAM-PLAN.md` is committed (`59fa7d2`).
3. Follow review and CI. On `d8ff03b2f0`, `Smoke / Deploy test (LXD, revision)`
   and `Snap / Build linux-arm64` timed out in bootstrap with `machine agent
   not yet present`; the other smoke jobs passed. The cause is unknown, so
   check whether it recurs on the new head. juju/juju#24054 also edits
   `commithook_test.go`, so expect a possible test-file conflict.
4. After landing, the coordinator reconciles the PoC: drop its correlated
   subqueries (`5e70fcbc84`, `0ed13ff885`, `3a8f0090c2`) for this version.

### Approved scope and decisions

The user chose U19 on `main`: the five queries in `domain/secret/state` and
`updateCharmSecret` in `domain/unitstate/state`, plus ordered revision
listings. No schema change.

- A CTE computes each secret's `MAX(revision)`, then joins back on the unique
  `(secret_id, revision)` key. The PoC's correlated subqueries were not
  copied because `domain/AGENTS.md` prefers CTEs.
- The defect is latent. The new tests also pass on the original queries, so
  they guard existing behavior rather than reproduce a visible bug.
- Expiry changes keep reporting the latest revision *with an expiry*, limited
  to the requested revisions if given.
- Secret listings came back in ID order, though `GROUP BY` did not guarantee
  it. An explicit `ORDER BY` keeps that order.
- `listCharmSecrets` limits the CTE to owned secrets. Without that, it
  scanned every revision in the model.
- Left alone: `getSecretsRotationChanges` also has `MAX` with `GROUP BY`, but
  its bare column depends on the `secret_rotation` key.

### Validation on 2026-12-30

Run on `a198b998b2`, and again on the code committed as `d8ff03b2f0` and as
`5fb36edfc3`:

| Check | Result |
|---|---|
| `make run-go-tests` with `-race -count=1` on `./domain/secret/... ./domain/unitstate/...` (tags `dqlite,libsqlite3`) | Passed |
| `go test -count=1` on the same packages (SQLite) | Passed |
| `golangci-lint run -c .golangci.yml` on the same packages | 0 issues |
| `txncheck "$PWD"` | Passed |

Run before the owned-secrets restriction was added:

- New tests against the original queries: passed.
- Both state suites with `MAX` changed to `MIN` in the latest-revision CTEs:
  all six new tests failed, as they should.

`sqlite3` comparison of a simplified charm-secret listing with 2,000 secrets
and 100,000 revisions: the owned-only CTE took about 1 ms, the original about
10 ms, and all variants returned the same rows. This is SQLite, not dqlite.
That was the two-CTE form in `a198b998b2`. With the single `owners` CTE, a
similar data set took 4-5 ms for three runs of the query, and the plan still
searches `secret_revision` by `secret_id` for app, unit and combined owners.

Live QA on 2026-12-30, on local LXD with the controller snap and agent built
from `a198b998b2` (4.2-beta1), not rerun on later heads: the secret steps in `pr.md` gave the
expected owner, revision, order and expiry for both owner kinds. Both lists
showed each secret once, and no warning or error mentioned secrets or the
database. The controller was then destroyed.

- The run used a private `JUJU_DATA` linked to the user's Juju LXD
  certificate; `pr.md` does not need that.
- The run also set the charm's `token` option. The start hook then left the
  workload in maintenance, so that line was dropped from `pr.md` and the
  steps wait for the agent instead. Deploying without it was not rerun.
- On `main`, `make go-install` plus `bootstrap --build-snap` is enough.
  Plain bootstrap installs the store's controller snap instead.

Not run: stress runs, the full pre-check and PostgreSQL.

## Earlier planning snapshot

Migrated from existing planning records on 2026-11-11. The text below retains
its original dates and revisions and does not describe the branch above.

Fixed, Stage 5, `5e70fcbc84` (five secret sites, correlated `MAX` subquery, `latestrevision_test.go`), `0ed13ff885` (order revisions), `3a8f0090c2` (unitstate). Upstream: `4.1-secret-latest-revision`.

## Recorded scope and evidence

The following entries preserve source snapshots, including superseded
heads. Use the current-state section above for the latest recorded action.

From `UPSTREAM-FIXES.md`:

`4.1-secret-latest-revision` | U19/X16 | not proposed |  | PoC implementation on Stage 5 (`5e70fcbc84`, `0ed13ff885`, `3a8f0090c2`); extract after the remaining #23688 review

### Upstream register snapshot

U19 | latent | `domain/secret/state/state.go` (`updateSecret`, `GetRotationExpiryInfo`, `fetchSecrets`, `listCharmSecrets`, `getSecretsRevisionExpiryChanges`); `domain/unitstate/state/commithook.go` `updateCharmSecret` | Bare columns beside `MAX(revision)` (DIALECT.md X16). They rely on SQLite's single-`MAX` rule to read the latest revision's row; with other aggregates or several join rows, the bare columns (policy, expiry, owner) may come from any row. The revision listing also had no `ORDER BY` (X17). **Found in Stage 9 run 3 (2026-11-05):** the controller unit's uniter failed with 42803. | Fixed, Stage 5, `5e70fcbc84` (five secret sites, correlated `MAX` subquery, `latestrevision_test.go`), `0ed13ff885` (order revisions), `3a8f0090c2` (unitstate). Upstream: `4.1-secret-latest-revision`.

<!-- Migrated from UPSTREAM-PLAN.md; historical evidence retains its revision. -->

### `4.1-secret-latest-revision`

After the remaining consumed-secret review (#23688), independently rewrite
five queries in `domain/secret/state/state.go`: `updateSecret`,
`GetRotationExpiryInfo`, `fetchSecrets`, `listCharmSecrets` and
`getSecretsRevisionExpiryChanges`, and the same pattern in
`domain/unitstate/state/commithook.go` `updateCharmSecret`. Explicitly
select the latest revision instead of relying on ungrouped columns beside
MAX, and order revision listings by revision number. Existing and new SQL
must pass regressions with multiple revisions, expiry/rotation rows and
both owner kinds. This does not duplicate the two local queries landed in
#23720.

#23720 has landed; #23688 remains open. Check its current
head and file ownership before dispatching this independent rewrite. A
PoC implementation exists (U19 in UPSTREAM-FIXES.md); an implementer may
read it but must validate on 4.1 independently.

## U19 provenance snapshot (2026-11-11 migration)

Fixed, Stage 5, `5e70fcbc84` (five secret sites, correlated `MAX` subquery, `latestrevision_test.go`), `0ed13ff885` (order revisions), `3a8f0090c2` (unitstate). Upstream: `4.1-secret-latest-revision`.
