# dqlite-returning-errors

[Shared direction](../../AGENTS.md) | [Upstream dashboard](../../UPSTREAM-PLAN.md) | [Validation](../../.github/skills/upstream-breakout/references/validation.md)

## Current state and next actions

Reserved 2026-11-30 by session `5c146e30-8df6-4d36-b037-f217ca4b7036`.
The bounded task is the stock 4.1 keymanager insert/lookup workaround:
test `RETURNING` error propagation and restore it only if SQLite and the
bundled real dqlite preserve retries, errors, IDs and zero-row behavior.
Keep existing-key handling and unknown-algorithm/no-stale-ID safeguards.
Branch/worktree: `4.1-keymanager-returning`,
`.worktrees/4.1-keymanager-returning`; base/head `96b6d6f80d` matches
the GitHub 4.1 ref as of this observation. Shared `_deps` is linked.
The sequence allocator, SQLair iteration issue, #920, unrelated nullable
Boolean work and the PoC restack are outside this bounded implementation.
They remain open follow-ups; this reservation does not claim their owners'
branches or establish completion of the broader dependency audit.

Blocked: a positive SQLair `INSERT ... RETURNING` regression using a
`BEFORE INSERT` trigger with `RAISE(ABORT, ...)` passes on real dqlite
1.18.8 but fails on SQLite: SQLair reports `sql: no rows in result set`
instead of the trigger constraint error. Pinned SQLair `bd54c4999dea`
calls `Rows.Close()` without checking `Rows.Err()` after failed iteration.
This would turn a real write error into keymanager's unknown-algorithm
error. Retain the insert/lookup workaround until the SQLair path is fixed
and tested. The diagnostic remains uncommitted in this worktree.

Prior evidence below retains its original dates and revisions; it does not
validate later heads.

<!-- Migrated from UPSTREAM-PLAN.md; historical evidence retains its revision. -->

### TODO: dqlite error reporting for `RETURNING`

Follow up independently of the targeted keymanager fix merged in
[juju/juju#23756](https://github.com/juju/juju/pull/23756). Other Juju queries,
including the shared sequence allocator, need portable `RETURNING` support;
do not treat this defect as a general prohibition on `RETURNING`.

The default-bases investigation reproduced a dqlite 1.18.6 error-response
bug: `query__batch` writes column metadata before stepping the statement.
When an `INSERT ... RETURNING` encounters a stale-snapshot write conflict,
the failure path appends an error without clearing the metadata. The client
reads the column count as the error code and Sqlair's `_sqlair_0` alias as
the message, hiding the retryable database error.

- [x] Locate the upstream fix:
  [canonical/dqlite#918](https://github.com/canonical/dqlite/pull/918) merged
  into `main` on 2026-11-04 as `366191c0d3f0`. It discards partial query
  responses on error and tests prepared/direct `RETURNING` constraint
  failures. Juju's bundled dqlite 1.18.6 does not contain it.
- [ ] Identify a release or approved backport containing that fix and
  integrate it into Juju's dqlite dependency.
- [ ] Verify Juju's actual dqlite dependency preserves retryable errors from
  `RETURNING` under contention, as well as successful returned IDs and
  zero-row results. Keep SQLite and PostgreSQL portability intact.
- [ ] Review other `RETURNING` call sites for exposure to this defect.
  Reconsider the keymanager insert/select workaround after the dependency
  fix is available and validated.

Related but distinct:
[canonical/dqlite#920](https://github.com/canonical/dqlite/pull/920) merged
on 2026-11-09 and preserves busy errors otherwise misreported as a nonempty
statement tail. Merge details are in UPSTREAM-DONE.md. Identify a release or
approved backport and validate Juju's actual dependency before treating this
path as fixed in Juju; the response-buffer fix alone does not resolve it.

Reproducer: `domain/keymanager/state/state_test.go`,
`TestEnsureUserPublicKeyConcurrentWrite`, using real dqlite. With the original
`RETURNING` implementation it produces the same `_sqlair_0` error as
[the failing CI job](https://github.com/juju/juju/actions/runs/42120009349/job/127569657575).
For now, keep the current fix limited to keymanager's insert followed by a
unique-key lookup in the same transaction; do not restore `LastInsertId`.

<!-- Migrated from UPSTREAM-DONE.md; historical evidence retains its revision. -->

## Landed dependency follow-up (2026-11-09)

[canonical/dqlite#920](https://github.com/canonical/dqlite/pull/920) merged
on 2026-11-09 at 07:29:32 UTC as
`b434264069050ac258646b89a31651385654be61`, with final head
`64251023b0857cf46599ffd3c0681da7e3bcf557`. It preserves busy errors
otherwise misreported as a nonempty statement tail, separately from #918's
partial-response correction. GitHub merge metadata was verified on
2026-11-09; no local validation or Juju dependency integration was performed.
Release/backport selection and validation against Juju's actual bundled
dependency remain in UPSTREAM-PLAN.md.
