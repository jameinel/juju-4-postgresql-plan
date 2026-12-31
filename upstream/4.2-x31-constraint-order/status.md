# X31 constraint order

## Current state

- Owner: session `d56fb582-26da-443e-b44e-b88850742c06`.
- Reserved 2026-12-31; branch `4.2-x31-constraint-order`, worktree
  `/home/jameinel/dev/go/src/github.com/juju/juju/.worktrees/4.2-x31-constraint-order`.
- Target: upstream `main` at `a6056f4a692fe1b51e7559741cb4a49fe32ff2a1`,
  fetched 2026-12-31.
- Head: `59647216a91a6daf1c8035d2496d7c6560ef5abd`, pushed to `origin`
  (`jameinel/juju`).
- State: published 2026-12-31; in review.
- PR: [juju/juju#24184](https://github.com/juju/juju/pull/24184), open against
  `main`. Head and body verified against [pr.md](pr.md). CI was still running
  at publication.
- Next: CI results, human review and the live QA in `pr.md`.

## Scope and acceptance

From the [candidate](../../UPSTREAM-CANDIDATES.md#x31-constraint-order).
Agreed with the user, 2026-12-31:

- Add `array_index INT NOT NULL` to `constraint_tag`, `constraint_space` and
  `constraint_zone`, with `UNIQUE (constraint_uuid, array_index)`. Keep the
  existing primary keys. Edit the base schema files; 4.2 is unreleased.
- Write the input slice index in the application, machine and model writers.
- Replace the implicit `rowid` in `v_application_constraint`.
- Order constraint reads by the stored position: application, model and
  provisioner lists, and machine spaces. Machine tags and zones stay sorted by
  name. The user revised this at pre-publication review: that order was
  already stable and no problem with it was reported.
- 4.1 payloads have no positions. The 4.1-to-4.2 transform numbers rows from
  0 per constraint, in the order received. The 4.1 export types do not change.
- Deleting a space may leave gaps; order is preserved.

Tests: non-alphabetical order through write, replacement, space deletion,
the 4.1 transform and 4.2 export/import. Validate on SQLite and real dqlite.

No prerequisites. juju/juju#23907 moves the schema files; use stock `main`
and coordinate later conflicts.

## Evidence

- 2026-12-31, at the base: `v_application_constraint` exposes `rowid` as
  `tag_order`, `space_order` and `zone_order`. Model, machine and provisioner
  reads have no order.
- juju/juju#22119 added insertion order because the Terraform provider saw
  reordered constraints as drift, so sorting by name is not an option.
- The export reads these tables without `ORDER BY`. A Python SQLite 3.46.1
  probe of `constraint_tag` and `constraint_space` returned insertion order
  from a table scan. SQLite does not guarantee it; not checked on dqlite.

## Validation

Run 2026-12-31 on SQLite (`go test -count=1 -tags=libsqlite3`) and real dqlite
1.18.8 (`make run-go-tests`, tags `dqlite,libsqlite3`):

- Packages: `domain/{schema,application,machine,model,provisioner,network,
  modelimport,export,recovery,constraints,status,removal}/...` and
  `internal/recovery/...`. All passed on both backends except
  `domain/application/state`, where the `TestConstraintFull` fixture reused
  index 0. After the fixture fix that package passed on both.
- `domain/model/state/model` was rerun on both after its order test was
  extended. Later production changes were limited to the machine reader;
  `domain/machine/...` was rerun on both and passed.
- `make rebuild-export` a second time produced no diff.
- `gci`, scoped `golangci-lint`, `txncheck` and `git diff --check` passed.
- Regression check with the old reads restored: the application, machine and
  provisioner order tests fail. The model test still passes, because SQLite
  uses the new `(constraint_uuid, array_index)` index for that query. No test
  isolates the model `ORDER BY`; it is needed because SQL gives no order
  without it.

Not run: live QA in `pr.md`, including 4.1-to-4.2 migration; `-race` except
for the model package on SQLite; PostgreSQL.

## Findings and PoC reconciliation

- The machine decoder randomized spaces and the provisioner decoder could
  repeat them. Both are fixed here, as ordered reads depend on them.
- `domain/constraints` puts included spaces before excluded ones when
  converting to core constraints. Existing behavior, not changed.
- After landing, the PoC can drop its PostgreSQL-only identity `rowid`
  columns on these tables (D17) and regenerate. Not started.
