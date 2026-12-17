# 4.1-storage-filesystem-attachment-row

[Shared direction](../../AGENTS.md) | [Upstream dashboard](../../UPSTREAM-PLAN.md) | [Validation](../../.github/skills/upstream-breakout/references/validation.md)

## Current state and next actions

### 4.2 retarget (2026-12-17)

The user directed this branch to 4.2 because 4.1.0 has shipped. The
current session is continuing the existing reservation; no other owner's
worktree or record was changed.

- Local branch/worktree: `4.1-storage-filesystem-attachment-row` (name
  retained for the existing PR).
- Current session: `d413c79a-ed5b-4b7e-8e3a-db1c5b9c960f`
  (user-directed continuation).
- Refreshed `upstream/main` base: `9752b75a4acf56b0964b059126c3b1e198894944`.
- Local head: `8a3b3120b2` (rebased, with 4.2 test adaptations).
- PR [#23766](https://github.com/juju/juju/pull/23766) targets `main`
  at published head `8a3b3120b2`. The user approved the force-with-lease
  push and base change; both were performed and verified on 2026-12-17.
- The merge hold remains: preserve sharing, verify reattachment and
  supported non-destructive recovery, and complete storage and 3.6/4.0/4.1
  migration QA. In particular, the new uniqueness index can reject
  colocated shared attachments and duplicate source data.

The rebase retains both original changes; the additional test commit uses
the current export types and verifies rejection after 4.1-to-4.2 payload
transformation. `make rebuild-export` generated no changes. The model
schema's versioned post-patch mechanism applies within a major/minor
release; 4.1-to-4.2 model transformation exists, but an end-to-end
upgrade or migration was not verified here.

Validation on the local head's tree passed on SQLite:

```sh
go test -race -p 2 -count=1 \
  -run 'Test(ImportSuite|ValidateSuite|InstanceSuite|V8Suite|ModelSchemaSuite)' \
  ./domain/modelimport ./domain/storage/service ./domain/storage/state \
  ./apiserver/facades/controller/migrationtarget ./domain/schema
```

The affected package suites also passed on real dqlite:

```sh
timeout 900s make run-go-tests \
  TEST_PACKAGES='./domain/modelimport ./domain/storage/service ./domain/storage/state ./apiserver/facades/controller/migrationtarget ./domain/schema' \
  TEST_ARGS='-race -p 2 -count=1 -timeout 12m' TEST_FILTER=Test
```

Main uses the system dqlite library; `pkg-config` reported 1.18.8.
Scoped `golangci-lint`, repository `txncheck`, `gci` and `git diff --check`
passed. Full pre-check and functional QA were not run.

### Prior recorded state

Migrated from existing planning records on 2026-11-11; no new GitHub
or validation check was performed for this migration. Evidence below
retains its original dates and revisions; it does not validate later heads.

- Previous owner/session: `fc0b395c-35d9-4277-ba1d-3bc4779db286`.
- Branch: `4.1-storage-filesystem-attachment-row`.
- Worktree: `.worktrees/4.1-storage-filesystem-attachment-row` under the primary checkout.
- Base: `148e09f015fe59237f382b9df1a468c15ee7fa42`.
- Recorded phase: blocked.

[#23766](https://github.com/juju/juju/pull/23766), head
`2bfbdc7d6077364266c0756ad9898dd8a830d8ee`: retain the merge hold and
ownership. The user's 2026-11-30 decisions and remaining compatibility,
recovery and QA gates are recorded below.

## Decisions and next actions (2026-11-30)

- Preserve existing shared-filesystem behaviour rather than prohibit new
  sharing across nodes. Supporting additional mount locations or completing
  shared-storage support is desirable but not required in this PR. Compare
  representative same-node and different-node attach/detach behaviour on
  the base and PR before deciding whether the proposed filesystem/node
  uniqueness constraint is compatible. Do not silently select or discard an
  attachment to resolve ambiguity.
- Temporary rejection of reattachment during cleanup is acceptable if the
  error clearly explains when to retry. Reproduce the relevant ordering and
  verify normal cleanup, the surfaced error and successful retry; this
  behaviour has not been validated end to end.
- Affected migrations must have a verified, supported, non-destructive
  source recovery path before merge, with migration tested after recovery.
  Diagnostic rejection and case-by-case assistance alone are insufficient.
  Do not assume one repair is safe for every duplicate or silently drop rows.
- Complete the outstanding storage and 3.6/4.0 migration functional QA.
  Correct the SQL/schema root cause on SQLite and real dqlite; a PostgreSQL
  boundary workaround is not acceptance, and PostgreSQL execution is not a
  stock-4.1 requirement.

Source inspection indicates that colocated machine units share a network
node and that the attach path creates another filesystem-attachment row,
which the proposed index would reject. Removal finds attachments by
filesystem/node without checking other unit users; the dead-cascade query
also selects alive filesystem attachments without a node filter. These are
compatibility risks to investigate, not confirmed end-to-end regressions.
The 4.0 model-DB duplicate precheck is tested before target model-DB import
writes; equivalent pre-write coverage of the entire legacy description
migration path and a general source repair are not established.

## Recorded scope and evidence

The following entries preserve source snapshots, including superseded
heads. Use the current-state section above for the latest recorded action.

From `UPSTREAM-PLAN.md`:

`4.1-storage-filesystem-attachment-row`, #23766 | **Hold merge; decision and QA required.** Head `2bfbdc7d60` replaces lowest-UUID selection with filesystem/node uniqueness and rejects legacy duplicates with diagnostics. Decide whether the migration and source-repair tradeoff is acceptable; no general safe repair is verified. Complete storage and migration QA before lifting the hold. Do not silently discard rows.

### Upstream register snapshot

`4.1-storage-filesystem-attachment-row` | U22/X16 (latent bug) | [#23766](https://github.com/juju/juju/pull/23766) | `65dbcae6a9` | open; user-requested local merge hold, invariant investigation and rework before merge; retain owner and do not settle semantics through UUID ordering

<!-- Migrated from UPSTREAM-PLAN.md; historical evidence retains its revision. -->

#### `4.1-storage-filesystem-attachment-row` — U22, latent bug (priority)

Published as [#23766](https://github.com/juju/juju/pull/23766); continue
on the existing branch, but **hold merge pending a decision and QA**.
Head `2bfbdc7d60` enforces filesystem/node uniqueness and rejects legacy
duplicates; the tradeoff and safe source repair remain unaccepted and
unverified. Storage and migration QA remain pending.

`domain/storage/state/instance.go` `GetStorageInstanceInfo` joins every
filesystem attachment on the unit's net node and collapses the fan-out
with `GROUP BY sa.uuid`. The schema does not forbid two filesystem
attachments for the same filesystem and net node, so dqlite returns an
arbitrary mount point. The earlier implementation picked the lowest
attachment UUID via a correlated subquery, dropped the `GROUP BY`, and moved
the `ORDER BY` out of the `FROM` subquery in both the attachment and the
block-device link queries. The regression used two filesystem attachments on the
same node; the PoC test failed 7 of 10 runs against the old query.
The current head uses a uniqueness index instead and prechecks duplicate
imports. It may reject a second attachment to colocated units and block
migration of affected 4.0 models; no general repair is verified. Do not
silently deduplicate data or lift the hold without approval. PoC: `640d3bcabf`.
