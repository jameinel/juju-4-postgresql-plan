# 4.2 raw SQL placeholders

[Dashboard](../../UPSTREAM-PLAN.md) | [Shared direction](../../AGENTS.md) |
[4.1 placeholders](../4.1-raw-sql-placeholders/status.md) |
[4.1 lifecycle assertions](../4.1-raw-sql-placeholders-indirect/status.md)

## Current state and next actions

On 2026-12-30, gfouillet's 2026-12-15 review (seven inline threads) was
addressed. With the user's approval, the branch was pushed, the
[PR description](pr.md) updated and the
[replies](reply-gfouillet-2026-12-30.md) posted in all seven threads; each was
verified. The threads were left unresolved. The remote and PR head is
`44216d4fb0828151b784274d99313200e90c689a`, following merge
`eebaa9998aef61fd92fa473711c0218042d13899` of `main` at
`a6056f4a692fe1b51e7559741cb4a49fe32ff2a1`.

User decisions: ban parameters in multi-statement queries instead of
counting per statement; report parameter names other than `$N`; fix the
`tests/tmp.*`, sibling-constant and aliased `MakePatch` findings; decline
local receivers and `*sql.Stmt`, documenting both; merge rather than rebase.

The merge numbered 259 anonymous parameters in 19 files, plus four queries in
a test table that the checker cannot see. The 14 merged package paths passed
with `-race -count=1` on SQLite and real dqlite 1.18.8. The
crossmodelrelations, checker and benchmark packages passed on SQLite. The
full-tree checker, scoped golangci-lint, txncheck, gci and `git diff --check`
passed. `STATIC_ANALYSIS=1 make pre-check` passed with `govulncheck` hidden
from `PATH` because of its memory use. It needed
`GOROOT="$(go env GOROOT)"`: without it, `go-licenses` reports missing module
information for standard-library packages, which explains the earlier
licence-check failure. Stress and functional controller QA were not run. The
LXD smoke deploy failure on the previous head was not diagnosed.

Next: check CI on the new head and await gfouillet's re-review.

On 2026-12-11, `main` advanced again after the approved push. Local merge
`161647626a8d6d51f0a5da2482ce50ddfc27863f` integrates
`f6c2211c82913b83d22c6842d6a928542215c649`, resolves recovery test
conflicts and numbers new recovery, generation and removal test SQL.
The user approved the additional push; the remote branch was verified at
`161647626a8d6d51f0a5da2482ce50ddfc27863f`.

On that merged tree, the recovery, generation and removal state suites
passed with `-race -count=1` on SQLite and real dqlite. The recovery replay
test passed with both builds; real-dqlite race stress completed 24 runs
without failures before the expected 31-second timeout. The full-tree
placeholder checker, scoped golangci-lint, txncheck, gci and
`git diff --check` passed. Full pre-check was not repeated after its
licence-check failure described below.

User-directed takeover on 2026-12-11 by session
`232d3a7c-b42f-4cb3-96e6-cebc7a0ecd73`. Local merge commit
`48c0dbd3fe8f1d28de3051b59ecded813c0ecf1b` integrates upstream `main`
at `044e96c7aa3c1a53c30f8ac42501853f6dc266ff`. The sole conflict was
resolved by retaining main's deletion of tests for the removed
`IsControllerCharm` method while preserving remaining numbered parameters.
The user approved the push on 2026-12-11; the remote branch was verified at
`48c0dbd3fe8f1d28de3051b59ecded813c0ecf1b`. GitHub's PR API initially
still reported the previous head, `40d5160981`, immediately after the push.

On the merged tree, Go 1.27.5 SQLite race tests passed for
`./domain/application/state` and `./scripts/sqlplaceholdercheck`. The
`TestCharmStateSuite` race tests passed through `make run-go-tests` using
the system dqlite 1.18.8 library. The full-tree placeholder scan, scoped
application-state golangci-lint, txncheck, gci and `git diff --check`
passed. `STATIC_ANALYSIS=1 make pre-check` stopped at the licence check:
`go-licenses` reported missing module information for standard-library
packages and failed to load dependencies. Later pre-check stages were not
run. Functional controller QA and the earlier CI bootstrap investigation
remain outstanding.

Previously, a user-directed rebuild on 2026-12-06 by session
`7b8c7af9-70a1-4638-9d47-52a261fb955c`. Branch
`4.2-raw-sql-placeholders`, worktree `../4.2-raw-sql-placeholders`.
Target: upstream `main` (4.2), base
`28aeff9d70747e39d25a14b076ebd5c508bc7cdb`; local code head
`40d51609810626ac10250cd6085e90152907bab3` as of 2026-12-09.
All seven commits are signed. The approved follow-up was pushed to
`jameinel/juju:4.2-raw-sql-placeholders` on 2026-12-09; the remote branch
and PR head were verified at the local head above.
The user authorized another local history rebuild for review revision 3.
On 2026-12-06, the approved force-with-lease push updated `jameinel/juju` from
`90a132aa589567fd4b67b525fa4a789522b79a46` to `8bc39c1392`; the
remote head was verified after the push. On 2026-12-06, the approved
[juju/juju#24054](https://github.com/juju/juju/pull/24054) was opened
ready for review against `main`; its head and body were verified.
The updated [PR description](pr.md), the previous
[review response](reply-checker-review.md), and a
[revision 3 response](reply-checker-review-r3.md) are prepared locally.
The updated description and [bot review reply](reply-van-cleef-2026-12-09.md)
were published on 2026-12-09 and verified against their drafts; the
[reply](https://github.com/juju/juju/pull/24054#issuecomment-7553178029)
is an issue comment on the 4.2 PR. Fresh CI was pending after the push.
Functional controller QA and investigation of the earlier failing controller
bootstrap remain outstanding.

The existing 4.1 branches and their PRs were not modified. Reconcile their
eventual review and landing separately; this record does not transfer their
reservations. Coordinate with the PostgreSQL test owner and the 4.2 schema
layout work before integrating these changes into the test stack.

## Implementation

- `ad6841f0d4`: replay the 4.1 direct raw SQL conversions without changing
  root `AGENTS.md`.
- `d16d770eed`: replay the 4.1 indirect mechanical conversions.
- `b457a690b2`: number additional mainline raw SQL test callers.
- `f97630025c`: replay the separate removal lifecycle assertion rewrite,
  eliminating its dynamically constructed `IN` lists.
- `917871653d`: add the reviewed sink-based SQL placeholder checker and run
  it alongside txncheck in Go static analysis. It includes package-local
  forwarding helpers, reasoned suppressions and bounded bind-count checks.
  Dynamic SQL and indirect callers may be missed; it is not PostgreSQL
  acceptance. The deliberate SQLite binding regression is exempted.
- `8bc39c1392`: number dynamic dqlite benchmark placeholders and exercise
  multirow and empty-input behavior.
- `40d5160981`: clarify the binding and benchmark invariants, move checker
  package documentation to `doc.go`, and restrict `PrepareContext` sink
  recognition to the two-argument form with regression coverage.

Number placeholders by first appearance to preserve SQLite/dqlite binding
and match numbered positional binding. SQLair expressions are not converted.
The separate empty-collection membership task
[`X2`](../sqlair-empty-in/status.md) was not implemented by the removal test
rewrite.

## Validation and remaining work

- The 98 affected package paths were tested with `-race -count=1` on SQLite
  and real dqlite, starting before the lifecycle rewrite was replayed:
  SQLite reported 93 passing packages and five without tests; dqlite reported
  94 passing packages and four without tests. The rewritten removal cascade
  cases were then rerun successfully on both backends.
- Real-dqlite race stress ran for 30 seconds with two workers: eight unitless
  watcher, 24 changestream and ten application watcher runs completed without
  failure; each bounded command ended with the expected timeout.
- The checker tests, full-tree scan, actual `run_linter` wrapper, scoped
  golangci-lint, txncheck, shellcheck, gci and `git diff --check` passed.
  Full-tree checker timings with a warm Go cache were 2.37–2.46 seconds for
  `go run` and 2.08–2.30 seconds for the compiled binary on this host.
- After checker review, `go test -race -count=1 ./scripts/sqlplaceholdercheck
  ./scripts/dqlite-bench` and `go test -race -count=1 -tags 'dqlite libsqlite3'
  ./scripts/dqlite-bench` passed on SQLite and real dqlite respectively.
  Real-dqlite race stress completed 50 runs without failures before its
  expected 31-second timeout. Checker vet, scoped golangci-lint, txncheck,
  gci, the full-tree checker and its static-analysis `run_linter` wrapper
  passed; a warm-cache scan took 2.63 seconds. Benchmark-package vet reports
  the pre-existing unbuffered signal channel at
  `scripts/dqlite-bench/main.go:264`.
- After revision 3, checker and benchmark SQLite race tests and the benchmark
  real-dqlite race tests passed. A bounded real-dqlite race stress run
  completed 50 runs without failures before its expected 31-second timeout.
  Checker vet, scoped golangci-lint, txncheck, gci, the full-tree checker and
  its static-analysis wrapper passed; a warm-cache scan took 2.80 seconds.
- The PR description's full-tree checker and three fixture QA examples were
  run: invalid embedded SQL and a bind-count mismatch produced the expected
  findings, while valid SQL and ordinary text produced none.
- Full `STATIC_ANALYSIS=1 make pre-check`, PostgreSQL execution and functional
  controller QA were not run locally. `make pre-check` only invokes the static
  suite when `STATIC_ANALYSIS` is set. These checks do not establish PostgreSQL
  acceptance or functional controller QA.
- On 2026-12-09, after bot feedback, `go test -race -count=1
  ./scripts/sqlplaceholdercheck ./scripts/dqlite-bench` and the
  `TestMigrationSuite/TestRawNumberedPlaceholderBinding` regression on SQLite
  and real dqlite (`-tags 'dqlite libsqlite3'`) passed. The repository
  `doc_go.py` check, scoped golangci-lint for the touched packages, checker
  vet, txncheck, full-tree placeholder scan, gci and `git diff --check` passed.
- CI at remote head `8bc39c1392`: static analysis failed because the checker
  package comment was not in `doc.go`; the local follow-up fixes that check.
  ARM snap bootstrap, LXD smoke and deploy jobs, MicroK8s smoke, and migration
  target bootstrap could not contact the controller API. The migration source
  controller bootstrapped successfully, but the locally built 4.2 target did
  not; its diagnostic step was canceled. The inspected CI logs do not establish
  the target controller's root cause, and no artifacts were available. The
  base commit's context-test smoke jobs were skipped, so they do not prove a
  baseline. Investigate with controller-side logs; do not assume infrastructure
  or a branch regression. The aggregate check failed.

## Bot review decisions

The user approved addressing feedback on both
[4.1](https://github.com/juju/juju/pull/24051#pullrequestreview-6216394491)
and [4.2](https://github.com/juju/juju/pull/24054#pullrequestreview-6216525805)
in this branch. All five dynamic 4.1 queries were already numbered here.
Preserve benchmark empty-insert errors, retain explicit lifecycle helpers, and
defer the pre-existing dbrepl dynamic identifier interpolation. No changes
were made to the 4.1 branch.
