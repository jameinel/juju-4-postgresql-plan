# X29 joins without a predicate

## Current state

- Owner: session `a2438492-5ce9-4c6d-9b62-572dc083652c`.
- Reserved 2026-12-30; branch `4.2-x29-joins`, worktree
  `/home/jameinel/dev/go/src/github.com/juju/juju/.worktrees/4.2-x29-joins`.
- Target: upstream `main` at `a6056f4a692fe1b51e7559741cb4a49fe32ff2a1`,
  verified against GitHub on 2026-12-30.
- Code commit: `45ce9e43b1c979ae41ab614fb599da121affebe8`, pushed with
  approval to `jameinel/juju:4.2-x29-joins` and verified 2026-12-30.
  Published as [juju/juju#24180](https://github.com/juju/juju/pull/24180)
  after approval; title, body, base and head verified 2026-12-30.
  Description: [pr.md](pr.md).
- Next: review and monitor CI. Functional QA, legacy migration and recovery
  remain pending.

## Scope and acceptance

In `v_model_all`, use `LEFT JOIN controller AS ctrli ON TRUE`, preserving
the model and NULL controller UUID when the singleton is absent. In
`v_secret_permission`, `v_secret_owner`, `v_machine_target_agent_version`
and `v_unit_target_agent_version`, use explicit `CROSS JOIN` for the
singleton model or agent version. Test cardinality when each singleton is
absent and present. Validate on SQLite and real dqlite; preserve released
schema and upgrade compatibility.

This is independent of juju/juju#23695. juju/juju#23907 moves affected
schema files; use stock `main`, and coordinate any later conflicts. The
PostgreSQL test infrastructure is not a prerequisite.

## Evidence (2026-12-30)

- The target's `domain/schema/doc.go` documents fresh bootstrap and
  export/transform/import across minor versions. `main` is 4.2-beta1;
  no supported 4.2 in-place upgrade relies on the changed base definitions.
- Focused singleton-absence/presence tests and the complete `./domain/schema`
  suite passed with SQLite and real dqlite. Dqlite used `make run-go-tests`,
  with `dqlite,libsqlite3` tags and host `pkg-config` version 1.18.8 matching
  `snaps/jujud/snapcraft.yaml`.
- Existing `TestRoundTripSuite/TestImportExportRoundTrip` passed on SQLite
  and real dqlite. It is a current-format round trip, not a 4.1 migration.
- `make rebuild-export` passed without generated diffs. Scoped
  `golangci-lint run -c .golangci.yml ./domain/schema/...`, `txncheck`,
  `gci` and `git diff --check` passed.
- No PostgreSQL execution, live controller QA, legacy 4.1 migration, recovery
  exercise, or CI run was performed. Cumulative in-place upgrade tests skip
  because there are no 4.2 post-patches.
- Referenced merged juju/juju#23695 in the PR draft. Its 4.1 storage detach
  query addressed comma/explicit join precedence, not these five views.

Commands for the full suites and round trip, run from the worktree:

```sh
go test ./domain/schema -count=1 -timeout 5m
make run-go-tests TEST_PACKAGES=./domain/schema \
  TEST_ARGS='-count=1 -timeout 8m' TEST_FILTER=.
go test ./domain/modelimport/state/model \
  -run TestRoundTripSuite/TestImportExportRoundTrip -count=1 -timeout 4m
make run-go-tests TEST_PACKAGES=./domain/modelimport/state/model \
  TEST_ARGS='-count=1 -timeout 4m' \
  TEST_FILTER=TestRoundTripSuite/TestImportExportRoundTrip
```
