# 4.1 raw SQL placeholders

[Dashboard](../../UPSTREAM-PLAN.md) | [Shared direction](../../AGENTS.md)

## Current state and next actions

Reserved 2026-12-04 by session `209582e1-3544-4cdb-bcf3-cb554929bf87`.
Branch `4.1-raw-sql-placeholders`; worktree `../4.1-raw-sql-placeholders`
with shared `_deps` symlink. Verified upstream 4.1 base:
`fe1be6951617f750ecb5dfb4877f18f6b34237cc`; local code head:
`221b0b44bf41b0c85b446d40c8304021893b671b`. The approved push to
`jameinel/juju:4.1-raw-sql-placeholders` was verified at that head on
2026-12-05. PR: [juju/juju#24051](https://github.com/juju/juju/pull/24051),
created with approval and verified at that head on 2026-12-05.

The first straightforward commit is pushed; the claim is retained. The user
subsequently requested the mechanical indirect replacements as a second
commit on this branch, in the same PR, and the non-mechanical removal test
life-check rewrite in a separate PR. The mechanical patch is committed as
`221b0b44bf41b0c85b446d40c8304021893b671b` and pushed. The ordering
checker remains separate future work.

Next: follow PR review and CI, and perform the documented functional QA.
The [PR description](pr.md) matches the published body. The separate
life-check PR, [juju/juju#24052](https://github.com/juju/juju/pull/24052),
was published with approval; see its
[branch record](../4.1-raw-sql-placeholders-indirect/status.md).

The second commit was independently audited against its parent: 1,108
changed literals in 85 files contain sequential replacements only, apart
from removing pre-existing trailing whitespace in one SQL literal. Formatted
identifier queries, SQL literals sliced to remove a leading newline, and a
test-only `MakePatch` were inspected; no shipped patch was edited.
The affected 37 packages passed SQLite and real-dqlite race suites before
the split. After combining with the first commit, the six overlapping or
changed-behavior packages passed both backend race suites. Three changed
application, relation and secret watcher cases ran for 30 seconds each
under real-dqlite race stress with four workers: 28, 24 and 36 runs,
respectively, without failures. Scoped golangci-lint, txncheck, gci and
`git diff --check` passed. No full static-analysis pre-check or functional QA
was run. An actual three-way merge with the life-check branch was clean.

## Scope and acceptance

Future idea: evaluate translating suitable raw SQL queries, including test
helpers, to SQLair instead of maintaining numbered placeholders. Scope and
classify exceptions separately; this is not part of the current replacement
or the proposed ordering checker.

- Directly replace straightforward raw SQL `?` bindings with
  first-appearance-ordered `$N`, preserving existing behavior, with coverage
  and suite validation. Document SQLite's first-appearance binding,
  including the surprising `$2` case, in applicable agent guidance.
- Inventory raw `database/sql` production calls and test fixtures. Include
  mechanical helper, variable and formatted-query replacements in the second
  commit. Exclude dynamic placeholder construction, mixed binding styles,
  shipped schema patch hash compatibility concerns and other nonmechanical
  cases for separate work. Avoid SQLair expressions, literal question marks,
  comments and non-SQL code.
- Do not update SQLair or introduce a PostgreSQL dependency in this patch.
  The user requests coordinating its landing with canonical/sqlair#195,
  which was open at `ae3d19efe2c69a284cd017da4cbdea19c2a0e1` on 2026-12-04.
  Whether a static checker can reliably detect reordered raw placeholders
  remains unresolved.
- Preserve SQLite/dqlite semantics and validate on both, including distinct
  multi-argument and repeated-value cases; explain first-appearance ordering
  and why it also conforms to numbered-parameter semantics. Run targeted
  suites and the applicable repository checks. PostgreSQL execution is not
  required and must be reported separately if used.
- H2.1's existing PostgreSQL test-enablement owner retains responsibility
  for SQLair adoption and removing the native SQLair rewriting bridge.
  Hand off the raw caller changes and remaining boundary decisions.

At the base, 521 tracked Go files contain `?`, including 209 domain test
files. A Go AST inventory found 3,524 SQL-looking string literals in 231
files. Both counts include false positives and are not a complete caller
inventory. `domain/removal/state/model/application_test.go` builds
variable-length `IN` bindings with `strings.Repeat`, so not every
replacement is a direct static substitution. Shared fixture changes can also
affect many packages and concurrently owned branches. Schema patch hashes
depend on statement text; check upgrade compatibility before changing any
persisted patch. No task branch, worktree, or same-head PR was found at
reservation.

## Initial implementation and validation (2026-12-04)

- Added raw binding guidance to root `AGENTS.md` and an existing database
  suite regression for first-appearance order and repeated named parameters,
  including `SELECT $2, $1, $2`.
- Converted bootstrap controller-node insertion and schema-version insertion
  to `$1`, `$2`. The latter changes an execution query, not patch contents.
- With `GOMAXPROCS=2` and `GOFLAGS=-p=2`, the full
  `./core/database/schema ./internal/database` packages passed with `-race`
  on SQLite and real dqlite. The latter used `make run-go-tests` and the
  `dqlite,libsqlite3` tags. The standalone ordering regression also passed
  on each backend. `gci` and `git diff --check` passed.
- At this initial checkpoint, no complete inventory, broad package suites,
  stress, lint, commit, push, PostgreSQL test, functional QA or PR had been
  completed.

## Direct literal conversion (2026-12-04)

Converted 2,382 direct static literals in 187 files using a temporary Go AST
tool. It selected the SQL argument of direct `database/sql`-style `Exec` and
`Query` calls, excluded generated files, existing named parameters, formatted
or commented SQL, multiple statements and numbered `?N`, and ignored question
marks inside quoted SQL. Each ordinary bind is numbered by first appearance.
The inventory and conversion log are in the session artifacts.

Manually traced and converted additional static changestream, watcher and
dbrepl statements; updated the corresponding SSH watcher expectations.
String variables, test helpers, formatted statements and patch-related SQL
still need classification. In particular, dynamic placeholder construction
and schema patch hashes belong outside this straightforward PR.

The 93 affected packages passed on SQLite and real dqlite with `-race`,
`-count=1`, and a 180-second per-package timeout. The SQLite run preceded the
manual changes; the six changed packages were rerun successfully on SQLite.
The dqlite run included those changes and used `make run-go-tests`,
`dqlite,libsqlite3`, `GOMAXPROCS=4` and `GOFLAGS=-p=4`.
Scoped `golangci-lint`, `txncheck`, `gci` and `git diff --check` passed.
`make pre-check` skipped static analysis; it was not a full pre-check.

Real-dqlite race stress ran for 30 seconds with four workers: changestream
read/watermark cases completed 80 runs without failure; operation unit and
machine task watchers completed 32 runs without failure; machine SSH-key and
container watchers completed 48; SSH request watchers completed 24. Each
command ended with the expected `timeout` status 124.

An independent AST comparison against the base verified 2,399 changed string
literals across 194 Go files: reversing sequential `$1`, `$2`, ... to `?`
recovered the original literal apart from trailing whitespace. The new
binding regression was inspected separately. This establishes the mechanical
change, not that every possible raw SQL caller has been converted.

Remaining indirect cases include query strings passed through test helpers,
formatted dbrepl SQL, dynamic `IN` lists and a test-only `MakePatch`. The
user requested these separately from the directly reviewable replacements.
The installed SQLair version uses named struct/map/slice input expressions;
canonical/sqlair#195 proposes rejecting raw `$N` in SQLair statements.

The user also requested a future static guard for raw numbered-placeholder
ordering, separate from this replacement commit. It must distinguish raw SQL
from SQLair and non-SQL strings, ignore quoted literals and comments, permit
reuse, and check first appearance rather than assuming `$N` is always
positional on SQLite. Decide its scope and handling of indirect or dynamic
SQL before implementation. At the base, some raw tests already used `$1`,
including `domain/machine/state/state_test.go` and
`domain/model/state/model/state_test.go`.
