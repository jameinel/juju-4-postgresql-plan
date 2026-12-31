# X18 ignored constraint errors

## Current state

- Owner: session `e824d07e-1b17-4098-8e5f-338527bb113f`; reserved
  2026-12-31 in a coordinator-approved reservation window.
- Target: upstream `main` at `a6056f4a692fe1b51e7559741cb4a49fe32ff2a1`,
  verified against GitHub on 2026-12-31.
- Branch: `4.2-x18-ignored-constraint-errors`, head
  `ca9d440e9d2100efdec533a8011a39bd60e7f6b1` (2026-12-31).
- Worktree: `/home/jameinel/dev/go/src/github.com/juju/juju/.worktrees/4.2-x18-ignored-constraint-errors`.
- Fork branch: `jameinel/juju:4.2-x18-ignored-constraint-errors`, pushed
  and verified at `ca9d440e9d2100efdec533a8011a39bd60e7f6b1` on 2026-12-31.
- PR: [juju/juju#24185](https://github.com/juju/juju/pull/24185), open
  against `main` and verified at `ca9d440e9d2100efdec533a8011a39bd60e7f6b1`
  on 2026-12-31. The published body matches the approved [PR text](pr.md).
- Next: commit this task's owned planning files; await review, CI and live
  QA. The shared claim was included in planning commit `52be4b1d39` by a
  concurrent session.

## Scope and acceptance

Fix the four X18 ignored unique or primary-key errors:
`ensureFutureUnitNetNode`, `RequireMachineReboot`, `AllowCloudType` and
`EnsureExternalUser`. Start with the net node insert. Use conflict handling
in the first three and check for the user before adding it in the fourth;
retain idempotency and the existing already-exists contract for other
`AddUser` callers. No schema change or PostgreSQL runtime dependency.

Exercise new and existing records, transaction usability and relevant error
behavior on SQLite and real dqlite. Run the affected package suites and the
validation guide's formatting and scoped checks. PostgreSQL is optional
diagnostic evidence, not a supported-backend substitute.

## Prerequisites and evidence

No known prerequisite. The queue is ranked first and the candidate is marked
ready. On 2026-12-31, the refreshed upstream `main` matched the local base;
no X18 branch, claim or matching open PR was found in the initial checks.
The harness record attributes at least 377 failing PostgreSQL tests to the
net node insert, 359 with no other known cause.

## Decision: concurrent external-user creation (2026-12-31)

The prescribed lookup avoids an insert error for an existing user, but the
referenced PoC change still returns nil inside the transaction if a concurrent
insert produces `UserAlreadyExists`. A lookup alone cannot prevent that race;
if a backend reports a uniqueness violation, the transaction may already be
aborted. The stock transaction runner commits when the callback returns nil
and rolls back when it returns an error.

Approved by the user: keep the lookup, but let `UserAlreadyExists` escape the transaction
callback so it rolls back, then translate that specific error to success
outside the transaction. This preserves the idempotent public contract and
other `AddUser` callers' duplicate errors without committing after a failed
insert.

## Implementation and focused validation (2026-12-31)

The three inserts now use SQL conflict handling; the net-node and reboot
inserts target their primary keys. `cloud_type.id` is `INT PRIMARY KEY`:
SQLite classifies an ID collision as a unique violation, which the old code
ignored. Its untargeted conflict clause preserves both ID and type collision
behavior. Other errors still propagate. External-user creation checks first
and rolls back a raced duplicate before converting it to success.

Focused tests passed with `-race` on default SQLite and with
`make run-go-tests` using `dqlite,libsqlite3` and host libdqlite 1.18.8,
matching `snaps/jujud/snapcraft.yaml`. They cover repeated net nodes and a
subsequent write, reboot idempotency and missing machines, both cloud-type
conflicts, external-user creation, existing and concurrent users, simulated
duplicate rollback, and the `AddUser` duplicate contract.

An intermediate focused run failed because a test assumed the wrapped
missing-machine error retained SQLite's extended error code. The regression
now checks that the foreign-key failure is not suppressed, matching the
existing public contract; subsequent focused runs pass. Two initial make
commands also failed due to shell quoting of the test filter; the successful
run quoted it for the make recipe.

## Final validation (2026-12-31)

The following ran against the content committed as `ca9d440e9d`:

- SQLite: `GOMAXPROCS=4 go test -p 1 -race -count=1 -timeout 15m
  ./domain/application/state ./domain/machine/state ./domain/cloud/state
  ./domain/access/state` passed all four package suites.
- Real dqlite: `GOMAXPROCS=4 make run-go-tests
  TEST_PACKAGES='./domain/application/state ./domain/machine/state ./domain/cloud/state ./domain/access/state'
  TEST_ARGS='-race -p 1 -count=1 -timeout 20m'` passed all four package
  suites with `dqlite,libsqlite3` build tags.
- A `-race` dqlite test binary passed 40 runs of
  `TestUserStateSuite/TestEnsureExternalUserConcurrent` under
  `stress -count 40 -p 2 -timeout 20s`. A prior timed run stopped at the
  timeout after 60 completed runs with no failures; it is not counted as
  a pass.
- `golangci-lint run -c .golangci.yml` passed for the four affected state
  packages; `txncheck "$PWD"` and `git diff --check` passed. `gci` was run
  on all touched Go files.
- PostgreSQL and live controller QA were not run. The concurrent test
  verifies the outcome, not that it forces the duplicate race; a separate
  injected duplicate error verifies rollback-before-success.

## PR QA revision (2026-12-31)

The user requested an isolated `GOBIN`, `make go-install` and a check of
4.2's controller-snap bootstrap. The draft uses `--build-snap` so the
controller runs this checkout's code. Without `--build-agent`, bootstrap
first looks for matching packaged workload tools and falls back to copying
the adjacent locally installed `jujuagentd` only if none are found.
`--build-agent` would force a source build of workload tools; this change
affects controller state, so the draft does not require that extra build.
The revised PR content needs fresh approval.

The user noted that unit placement alone did not exercise external-user
creation, and preferred simpler local-user QA over setting up an identity
provider. The draft checks local creation and duplicate errors, explicitly
not as a substitute for testing external login. It identifies external
login, reboot requests, cloud-type setup and a forced login race as outside
the proposed live QA. These instructions have not been run.
