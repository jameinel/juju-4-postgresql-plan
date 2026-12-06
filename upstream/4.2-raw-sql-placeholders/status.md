# 4.2 raw SQL placeholders

[Dashboard](../../UPSTREAM-PLAN.md) | [Shared direction](../../AGENTS.md) |
[4.1 placeholders](../4.1-raw-sql-placeholders/status.md) |
[4.1 lifecycle assertions](../4.1-raw-sql-placeholders-indirect/status.md)

## Current state and next actions

User-directed rebuild on 2026-12-06 by session
`7b8c7af9-70a1-4638-9d47-52a261fb955c`. Branch
`4.2-raw-sql-placeholders`, worktree `../4.2-raw-sql-placeholders`.
Target: upstream `main` (4.2), base
`28aeff9d70747e39d25a14b076ebd5c508bc7cdb`; local code head
`90a132aa589567fd4b67b525fa4a789522b79a46`. All six commits are signed.
The user authorized rebuilding the previously pushed history. On 2026-12-06,
the approved force-with-lease push updated `jameinel/juju` from
`470220be6f9f0a182c16efefa4c0d073e50579f5` to the local head above; the
remote head was verified after the push. No 4.2 PR has been opened. A
prospective [PR description](pr.md) and
[review response](reply-checker-review.md) are prepared locally; functional
QA remains to be performed.

The existing 4.1 branches and their PRs were not modified. Reconcile their
eventual review and landing separately; this record does not transfer their
reservations. Coordinate with the PostgreSQL test owner and the 4.2 schema
layout work before integrating these changes into the test stack.

## Implementation

- `ad6841f0d4`: replay the 4.1 direct raw SQL conversions without changing
  root `AGENTS.md`.
- `6609e19318`: replay the 4.1 indirect mechanical conversions.
- `b096005423`: number additional mainline raw SQL test callers.
- `890e8d978a`: replay the separate removal lifecycle assertion rewrite,
  eliminating its dynamically constructed `IN` lists.
- `97e2f3f263`: add the reviewed sink-based SQL placeholder checker and run
  it alongside txncheck in Go static analysis. It includes package-local
  forwarding helpers, reasoned suppressions and bounded bind-count checks.
  Dynamic SQL and indirect callers may be missed; it is not PostgreSQL
  acceptance. The deliberate SQLite binding regression is exempted.
- `90a132aa58`: number dynamic dqlite benchmark placeholders and exercise
  multirow and empty-input behavior.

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
- Full `STATIC_ANALYSIS=1 make pre-check`, PostgreSQL execution, functional
  controller QA and CI were not run. `make pre-check` only invokes the static
  suite when `STATIC_ANALYSIS` is set. No PR or publication is authorized by
  these validation results.
