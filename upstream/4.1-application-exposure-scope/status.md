# 4.1-application-exposure-scope

[Shared direction](../../AGENTS.md) | [Upstream dashboard](../../UPSTREAM-PLAN.md) | [Validation](../../.github/skills/upstream-breakout/references/validation.md)

## Current state and next actions

2026-12-17: User-directed retarget to 4.2. The local branch
`4.1-application-exposure-scope` in the matching worktree was rebased onto
`upstream/main` at `9752b75a4acf56b0964b059126c3b1e198894944`; local head
is `9f8fe0ac5a`. The prior local head was `39c45f1258`. With separate user
approval, force-pushed the branch with a lease against `4e66f7c449`,
retargeted juju/juju#23723 from `4.1` to `main`, and published the
user-edited description. GitHub reports head `9f8fe0ac5a`, mergeable,
and review required. The published body matches `pr-4.2.md` byte for byte.

The released 4.1 export format and 4.0-to-4.1 transform are unchanged.
The 4.1-to-4.2 transform separates wildcard and endpoint exposure and
deduplicates old wildcard rows. The new 4.2 schema, export, import,
recovery and triggers were regenerated against main. Fresh 4.2 schema
and 4.0/4.1 payload transformation are covered; live controller and
migration QA have not been performed. Preserve the combined global/INT
primary-key guard obligation with juju/juju#23724 when the changes meet.

Validation on the rebased branch:

- SQLite `go test -race -count=1 -timeout 15m` passed for schema,
  application, application/service, application/state, network/state,
  modelimport, recovery/state and removal/state/model after correcting
  the migration and recovery tests. The two corrected packages were rerun
  separately; the other packages passed in the initial run.
- Real dqlite `make run-go-tests` with `-race -count=1` passed the same
  eight packages. After regenerating triggers with the main generator,
  focused schema, watcher, 4.0/4.1 migration and recovery tests passed on
  SQLite and real dqlite.
- Exposure watcher race stress completed 168 SQLite and 10 dqlite runs
  without failures before their intentional 31-second outer timeouts.
- Scoped golangci-lint passed with and without `dqlite,libsqlite3` tags;
  txncheck passed. `git diff --check upstream/main` reports two trailing
  spaces emitted by the existing trigger generator in new `WHEN` lines.
- Full pre-check, functional controller QA and live 4.0/4.1-to-4.2
  migrations remain unrun. PostgreSQL was not tested.

The published 4.2 description is in [pr-4.2.md](pr-4.2.md). The older
description in `pr.md` is historical and must not be reused.

## Historical state

Migrated from existing planning records on 2026-11-11; no new GitHub
or validation check was performed for this migration. Evidence below
retains its original dates and revisions; it does not validate later heads.

Ownership is not established by this historical review entry. Confirm
the current owner before modifying an existing branch or worktree.

Reported checks have no failures or pending jobs; obtain approval. Rebase/regenerate onto `4.1` after charm lands. Preserve wildcard API/view semantics, legacy scope split/deduplication, reset-to-alpha and deletion rollback/errors.

## Review artifacts

Saved text retains its original content and may predate the published PR.
Compare against GitHub before preparing an update; publication needs
explicit approval of the exact content and action.

- [pr.md](pr.md)

## Recorded scope and evidence

The following entries preserve source snapshots, including superseded
heads. Use the current-state section above for the latest recorded action.

From `UPSTREAM-DONE.md`:

`4.1-application-exposure-scope`, #23723 | U15, exposure | Separate application-wide wildcard exposure from endpoint-specific rows and require endpoint IDs in endpoint tables.

### Upstream register snapshot

`4.1-application-exposure-scope` | U15 (exposure + combined guard) | [#23723](https://github.com/juju/juju/pull/23723) | `4e66f7c449` | open; no failing/pending reported checks; approval required; rebase/regenerate after charm lands; cherry-picked onto PoC Stage 5 (D43)

Related scope and shared historical evidence: [4.1-nullable-primary-keys](../4.1-nullable-primary-keys/status.md).
