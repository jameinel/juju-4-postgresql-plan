# 4.1 SQLair query pilot

[Dashboard](../../UPSTREAM-PLAN.md) | [Shared direction](../../AGENTS.md)

## Current state and next actions

**Closed unmerged on 2026-12-29** by user decision, at `db9a92cedf`. No
comment was posted. juju/juju#24054 already numbers the three queries this
pilot converted. The branch and worktree remain, and the reservation stays
until released. No further work is planned.

### Before closing

Reserved 2026-12-05 by session `8e05f332-d625-426f-9c20-17420160bc72`
with coordinator approval for an exclusive reservation window. Candidate
branch `4.1-sqlair-query-pilot`. Verified upstream 4.1 base:
`fe1be6951617f750ecb5dfb4877f18f6b34237cc`. Worktree:
`../4.1-sqlair-query-pilot`, with shared `_deps` symlink. Local head:
`db9a92cedf8335c021ed984aa7f7a6f7fad08284`. Pushed with approval to
`jameinel/juju:4.1-sqlair-query-pilot` and verified at that head on
2026-12-05. Draft PR
[juju/juju#24053](https://github.com/juju/juju/pull/24053) was published with
approval and verified at that head, including its [body](pr.md). Next:
review the pilot's readability, the added lookup checks and whether and how
to expand it.

## Scope and acceptance

- Evaluate a small independent pilot of SQLair for representative
  multi-argument test queries, keeping awkward queries raw. Compare
  readability and patch size with numbered placeholders before expanding.
- Preserve query results, no-rows behavior, transaction semantics and test
  intent. Use existing SQLair and transaction helpers where practical.
- This is an experimental alternative overlapping
  [juju/juju#24051](https://github.com/juju/juju/pull/24051). Do not alter
  its branch, worktree, PR or reservation.
- Validate affected behavior and packages on SQLite and real dqlite; apply
  relevant race, formatting and static checks. Record limitations and
  exceptions rather than forcing unsuitable conversions.
- Report the concrete comparison to the coordinator before expanding.
  Push and publication each require separate approval.

## Pilot evidence (2026-12-05)

The pilot converts the six-value secret-permission insert, the three-value
secret-revision insert and the two-key consumer lookup in
`domain/unitstate/state/commithook_test.go`. A test-only `execSQLair` helper
prepares and runs mutation statements; it does not replace the raw helper or
hide retrieval and no-row semantics. Named map keys make the insert bindings
visible, at the cost of repeating their names. The lookup also requires
result tags, explicit SQLair output mappings and `sqlair.ErrNoRows`; it is
longer than the raw version. Statement preparation is direct, avoiding the
state cache's query-text-only key for test helper arguments.

The patch is 50 insertions and 15 deletions across two files, including the
helper and additional missing/mismatched consumer checks. Numbered
placeholders alone would be a substantially smaller edit for these three
queries. This is a sample, not a complete raw-query inventory; dynamic
queries and queries outside this package remain unclassified.

The pilot also adds calls to `getSecretConsumer` for a missing row before
creation and for mismatched secret and unit keys afterward. They exercise the
translated helper's `sqlair.ErrNoRows` and predicate handling; they add test
coverage beyond a mechanical translation, not production behavior. The
user raised this scope distinction. The pre-creation missing-row check is
redundant with the mismatched-key no-row checks; no decision to remove it
has been made.

Final-head validation:

- `go test -race -count=1 -timeout 240s ./domain/unitstate/state`: passed on
  SQLite.
- `timeout 300s make run-go-tests TEST_PACKAGES=./domain/unitstate/state
  TEST_ARGS='-race -count=1 -timeout 240s'`: passed on real dqlite with
  `dqlite,libsqlite3` tags and bundled dependencies.
- Scoped `golangci-lint`, repository-wide `txncheck`, `gci` on both touched
  Go files, and `git diff --check`: passed.
- Tests and lint used `GOMAXPROCS=4` and `GOFLAGS=-p=4`. No PostgreSQL test,
  full static-analysis pre-check, functional QA or stress run was performed.
- At the initial draft-PR check, conventional commits, JAAS smoke and Read
  the Docs were pending; unit tests and other draft checks were skipped.
- At 2026-12-05 15:01 EST, the published draft's conventional-commit, JAAS
  smoke, CLA and Read the Docs checks passed; unit tests and other draft
  checks remained skipped.
