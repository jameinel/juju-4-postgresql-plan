# 4.2-postgresql-tests

[Integration plan](../4.1-postgresql-tests/integration-plan.md) |
[H3 contract](../4.1-postgresql-tests/h3-plan.md) |
[4.1 history](../4.1-postgresql-tests/status.md) |
[Dashboard](../../UPSTREAM-PLAN.md)

## Current state and next actions

User-directed transfer on 2026-12-07 to session
`4b0c0c9d-3004-473a-8657-65da19cad31b`. Branch
`4.2-postgresql-tests`, worktree `../4.2-postgresql-tests`, targets upstream
`main` (4.2). Its clean local HEAD is
`6e06052e2f36a5ee948ec231c3452c78e77d968d`, identical to the clean
`4.1-postgresql-tests` worktree and its published fork branch. No cherry-pick
or rebase was needed for this transfer. The 4.2 branch is not published.
No open PR for the 4.1 harness branch was found on 2026-12-07.

The existing head is based on `upstream/main` at
`28aeff9d70747e39d25a14b076ebd5c508bc7cdb`, as last fetched locally; refresh
the target before subsequent integration. It carries ordered sources
`7c6760375c` and layout `a73d562045` as prerequisites. The 4.1 branch is
superseded for this work, but its local worktree, branch and published ref
are retained. The [4.1 record](../4.1-postgresql-tests/status.md) preserves
the detailed design and revision-specific evidence.

- H1 and H2 are implemented; H3a needs its source audit refreshed, H3b
  translation is partial, and H3c full-schema acceptance is incomplete.
- H2.1 sqlair adoption and H3.1 empty-collection handling gate affected H4
  acceptance. H4 shared-suite enablement, CI and full job timing remain
  incomplete. Earlier focused tests do not establish these gates.
- Continue H3 against the 4.2 source and retain the independent ordering and
  layout prerequisite; coordinate with
  [juju/juju#23907](https://github.com/juju/juju/pull/23907) and the
  [4.2 raw-placeholder work](../4.2-raw-sql-placeholders/status.md).
  Refresh upstream and audit their final heads before integration.
- The separately owned 4.1 CI and disposable-integration reservations remain
  unchanged. Coordinate their 4.2 continuation with their owner; no new
  branches, implementation or transfer of those reservations is implied.

The existing [integration plan](../4.1-postgresql-tests/integration-plan.md)
and [H3 contract](../4.1-postgresql-tests/h3-plan.md) remain the active
contracts, with historical baselines identified in place. PostgreSQL controller
runtime support and unrelated shared SQL fixes remain outside this branch.
Publication requires separate approval.
