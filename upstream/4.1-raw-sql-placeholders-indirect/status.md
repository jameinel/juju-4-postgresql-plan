# 4.1 remaining raw SQL placeholders

[First branch](../4.1-raw-sql-placeholders/status.md) |
[Dashboard](../../UPSTREAM-PLAN.md) | [Shared direction](../../AGENTS.md)

## Current state and next actions

Reserved 2026-12-04 by session `209582e1-3544-4cdb-bcf3-cb554929bf87`.
Branch `4.1-raw-sql-placeholders-indirect`; worktree
`../4.1-raw-sql-placeholders-indirect` with shared `_deps` symlink.
Verified upstream 4.1 base:
`fe1be6951617f750ecb5dfb4877f18f6b34237cc`; local head
`4b3d8ea9094257afa9fd74a9f5ca2ee1d00eb87b`. The approved push to
`jameinel/juju:4.1-raw-sql-placeholders-indirect` was verified at that head
on 2026-12-05. PR: [juju/juju#24052](https://github.com/juju/juju/pull/24052),
created with approval and verified at that head on 2026-12-05.

The user requested moving the mechanical replacements to a second commit on
the first branch, in the same PR, and reserving this branch for a separate PR
containing the non-mechanical removal test life-check rewrite. The mechanical
patch was transferred with a clean three-way apply and committed on the
first branch. This branch contains only the life-check rewrite, committed as
`4b3d8ea9094257afa9fd74a9f5ca2ee1d00eb87b`.

Focused `TestApplicationSuite/TestEnsureApplicationNotAliveCascade` cases,
including single and multiple UUID inputs, passed with `-race -count=1` on
SQLite and real dqlite after isolation. Scoped golangci-lint and gci passed.
An earlier dqlite command failed because `TEST_FILTER` contained an
unquoted shell pipe; corrected individual and full-suite commands passed.

The first branch patch failed a plain apply check on three overlapping files,
but the mechanical patch applied cleanly in the other direction with a
three-way apply. An actual `git merge-tree --write-tree` against the final
first-branch head was clean. Both PRs were published with separate approvals.

Next: follow PR review and CI. The [PR description](pr.md) matches the
published body.

## Scope and acceptance

- The user redirected mechanical indirect SQL replacements to the first
  branch. Keep the dynamic removal test assertion rewrite in this independent
  branch and separate PR. The ordering checker remains separate future work.
- Start from stock 4.1, not the first branch. Exclude its mechanical changes
  and record merge dependencies and conflicts if they arise.
- Preserve the life-check assertions, including duplicate UUID rejection and
  the original nonempty input precondition. Explain that per-entity checks
  use separate database reads rather than one aggregate query.
- Validate the changed tests against SQLite and real dqlite, including
  materially distinct single and multiple UUID inputs. No PostgreSQL
  dependency or SQLair update belongs here.
- Cross-reference the first PR and this PR after both are prepared; do not
  publish either without approval of its exact text and action.
