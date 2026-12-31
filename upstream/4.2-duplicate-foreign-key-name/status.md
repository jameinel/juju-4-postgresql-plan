# Duplicate foreign key name

## Current state

- Owner: session `9acc3352-f9f4-4804-9e11-ff41bc6449ea`.
- Reserved 2026-12-31; branch `4.2-duplicate-foreign-key-name`, worktree
  `/home/jameinel/dev/go/src/github.com/juju/juju/.worktrees/4.2-duplicate-foreign-key-name`.
- Target: upstream `main` at `a6056f4a692fe1b51e7559741cb4a49fe32ff2a1`,
  fetched 2026-12-31.
- Head: `32a8ffd359f58eb0b1424826f762ca3bb1b63d64`, pushed to
  `jameinel/juju:4.2-duplicate-foreign-key-name` with approval, 2026-12-31.
- PR: [juju/juju#24183](https://github.com/juju/juju/pull/24183), opened on
  `main` with approval, 2026-12-31; head and [description](pr.md) verified.
  The user directed that QA needs no bootstrap, because only a constraint
  name and a schema assertion change.
- Next: monitor CI and request review.

## Scope and acceptance

From the [candidate](../../UPSTREAM-CANDIDATES.md#duplicate-foreign-key-name):
`application_remote_consumer` declares two constraints named
`fk_offer_connection_uuid`. Rename only the one that references
`application`, to `fk_offer_connection_application_uuid`.
`offer_connection_uuid` must still reference both `application` and
`offer_connection`. Validate on SQLite and real dqlite.

No prerequisites. juju/juju#23907 moves the schema file and
juju/juju#24161 edits it; use stock `main` and coordinate later conflicts.

## Evidence

- 2026-12-31, at the base: a scan of the schema SQL found no other table
  with a repeated constraint name, and no use of the name outside this DDL.
- `domain/schema/doc.go` permits base-file changes while no supported
  in-place upgrade depends on them. `main` is unreleased 4.2; model
  migration imports into a new database using the destination schema.
- 2026-12-31, change content of `32a8ffd359`: the uniqueness test failed
  before the rename, naming only `application_remote_consumer`; the test for
  both foreign keys passed before and after.
- SQLite: `./domain/schema`, `./domain/crossmodelrelation/...` and
  `./domain/removal/state/model` passed. Real dqlite 1.18.8, through
  `make run-go-tests`: `./domain/schema` and
  `./domain/crossmodelrelation/state/model` passed.
  `TestRoundTripSuite/TestImportExportRoundTrip` passed on both; it is a
  current-format round trip, not a 4.1 migration.
- `make rebuild-export` produced no diff. `gci`, scoped `golangci-lint`,
  `txncheck` and `git diff --check` passed.
- Not run: PostgreSQL, live controller QA, 4.1 migration, recovery.

## PoC reconciliation

After landing, the PoC integration owner can drop the Stage 4 override that
renames this constraint; it uses the same new name.
