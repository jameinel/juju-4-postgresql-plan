# 4.1-schema-layout

[Shared direction](../../AGENTS.md) |
[Upstream dashboard](../../UPSTREAM-PLAN.md) |
[Integration plan](../4.1-postgresql-tests/integration-plan.md)

## Current state

On 2026-12-29, the session coordinating the
[4.2 move](../../MIGRATION-4.2.md) rebased the branch onto upstream `main` at
`a6056f4a692f` with the user's approval, and pushed it to juju/juju#23907 the
same day.

| | |
|---|---|
| Published head (juju/juju#23907) | `57fb7bba0f`, three commits, force-pushed 2026-12-30 with the user's approval; answers the Van Cleef review |
| Previous heads | `c4dc482eb9`, kept locally as `4.1-schema-layout-before-20261230`; `4bdc264081`, kept as `4.1-schema-layout-before-20261229` |
| Blockers | No human reviewer requested; CI was pending just after the push |
| Handoff | Review response complete, 2026-12-30. The session doing the 4.2 move has no pending edits here. |
| Description | [Published](pr-main.md) 2026-12-30 with two added paragraphs, verified |
| Van Cleef reply | [Posted](reply-van-cleef-20261230.md) 2026-12-30 as [a PR comment](https://github.com/juju/juju/pull/23907#issuecomment-8234307155), verified |

### Van Cleef review, 2026-12-30

The user agreed these decisions. Fixes are folded into the existing commits.

- Items 2–4: 13 views moved, two of them not named in the review.
  `v_machine_is_controller` is at the end of `0210-application.sql`, after
  `application_controller`. The views still away from their `main` files each
  need a later table.
- Numbering: the user asked for no in-between numbers in the first layout to
  land on `main`. The two that remained were renumbered to the end, which no
  dependency prevents: `0045-controller-k8s-service.sql` to `0360` and
  `0175-charm-scriptlet.sql` to `0410`. The user chose this over folding them
  into `0040-controller.sql` and `0170-charm.sql`.
- Item 5: missing-object branches kept, because `json_each` reaches both. The
  view check now skips `sqlite_` names. Two test cases added.
- Items 6 and 8: done. Items 1 and 7 and both architecture notes: no change;
  reasons are in the reply.

Validation at `57fb7bba0f`. Its Go code is identical to the earlier local head
`413b0dca6d`, where the full schema comparison and `txncheck` ran:

- At `413b0dca6d`, the assembled controller and model schemas, including Go
  triggers, had the same 1,491 objects as `main`, ignoring comments and
  whitespace, and the same 420 seed rows apart from one creation timestamp.
  The schemas built from the SQL files alone are the same at both heads.
- `-race` passed on SQLite for `domain/{schema,agentbinary,modelmigration,access}`,
  the operation, secret, machine, application, cloud, credential and model state
  packages, and `generate/{openfgamodelgen,recovery,export}`.
- `-race` passed on real dqlite for `domain/{schema,agentbinary,modelmigration}`,
  the operation, secret and machine state packages, and `internal/database`.
- `go generate ./domain/schema/...` and `make rebuild-export` left no changes.
  SQLFluff 3.0.7, scoped `golangci-lint`, `go vet` and `git diff --check`
  passed.
- Not run: live bootstrap QA at this head, `make pre-check`, the full suite.

Cross-branch effect: the layout and patch hashes changed from `c4dc482eb9`;
the number of patches did not. The independent PostgreSQL harness and PoC
Stage 2 should take their layout from the new head.

### Rebase, 2026-12-29

What changed in the rebase:

- `main`'s edits to moved definitions were carried over: `IS NOT NULL` in
  place of `IIF`, and no `'utc'` modifier in the timestamp defaults.
- The controller files `main` added follow the existing ones, in `main`'s
  order: `0330-openfga.sql`, `0340-user-macaroon.sql` and
  `0350-openfga-model-v1.sql`. Their generator, test, workflow, lint-ignore,
  package comment and migration manifest references were updated.
- `0045-controller-k8s-service.sql`, `0175-charm-scriptlet.sql` and
  `0400-generation.sql` are now numbered in the first commit. The published
  first commit left them under their old numbers and failed its own ordering
  test; each of the first two rebased commits passes the schema tests.
- The merge-forward skill now removes stale DDL snapshots from both the old
  and the `dqlite` directories. This is new content in the PR.

Validation at `c4dc482eb9`:

- Building both schemas from the SQL files in SQLite gives the same 213
  controller and 521 model objects and the same seed rows as `main`. The
  comparison ignores order, comments and whitespace; it does not cover
  triggers added from Go.
- `-race` passed for `domain/schema`, `domain/agentbinary`,
  `domain/modelmigration`, `domain/access`, `domain/operation/state` and
  `generate/{openfgamodelgen,recovery,export}`.
- Real dqlite (`make run-go-tests`) passed for `domain/schema`,
  `domain/agentbinary`, `domain/modelmigration`, `domain/operation/state` and
  `internal/database`.
- `go generate ./domain/schema/...` left no changes. SQLFluff 3.0.7, `gci`,
  `go vet` and `git diff --check` passed.
- Live QA passed on 2026-12-30, dqlite on local LXD, against the base
  `a6056f4a692f`. Both builds bootstrapped, created a model and brought
  `ubuntu-lite/0` to active. The schemas read from the running databases hold
  the same 365 tables, 650 indexes, 400 triggers and 80 views. The only
  difference is trailing whitespace in a `v_secret_permission` comment.
- `go generate ./domain/schema/...` and `make rebuild-export` left no changes
  and did not recreate the old directories.
- Not run: `make pre-check`, the full test suite.

CI at `c4dc482eb9` (run 52674125161, attempt 2, checked 2026-12-30 17:00
UTC): one job fails, and it does not block merging.

- "Export Version" fails because `main` lists `4.0.12` and the 4.0 branch
  `4.0.18`. Other PRs fail the same way. It is not a required check, and
  "Check Tests Passed" does not depend on it.
- "Smoke / Deploy test (LXD, revision)" failed at first with "machine agent
  not yet present", and passed when the user reran it with no code change.
  `main` run 50100106429 failed the same way on 2026-12-17. The cause is not
  established.
- "Check Tests Passed" now passes.

The corrected description fetches the PR by number instead of pinning
commits, builds and bootstraps the controller snap, adds the SSH key that
`juju ssh` now needs, and reads the schemas through `jujud.db-repl`. Its
commands were run in the QA above with an ed25519 client key; an older RSA
client key was not tried.

Reordering changes the 4.2 base-schema hash chains, so earlier 4.2
prerelease databases cannot upgrade in place across the change.

### Previous rebase, 2026-12-04

On 2026-12-04, session `2917e35a-73f5-4313-af07-cb7ed080984c`
rebased `4.1-schema-layout` onto upstream `main` at
`9997103bac41fbfbd02518017cd1541ac77ced71`. The clean local head is
`4bdc2640813eb4dff5202681b6c95e0e41a199da`. The branch retains the
ordering and layout commits and adds a correction to an operation schema
path. New mainline schema files were placed after their dependencies and
the generation trigger was relocated.

[#23907](https://github.com/juju/juju/pull/23907) targets `main` at
`4bdc2640813eb4dff5202681b6c95e0e41a199da`; the standalone #23890
closed without merging. The user pushed the rebased branch over SSH after
the authorized HTTPS push was rejected for missing `workflow` scope. The
reviewed [main-target description](pr-main.md) was published and verified
byte-for-byte. The older [PR draft](pr.md) is historical and does not
describe the current branch.

`go test` passed for `./domain/schema`, `./generate/ddlgen`,
`./domain/agentbinary`, `./domain/modelmigration` and
`./domain/operation/state`; the schema, agentbinary and modelmigration
packages also passed with `-race`. Generation of the relocated generation
trigger left no changes. `git diff --check` passed. Live bootstrap,
real-dqlite tests, full pre-check and functional schema comparison were
not run on the rebased head. Reordering changes the 4.2 base-schema hash
chains, so earlier 4.2 prerelease databases cannot upgrade in place across
the change.

### Previous combined layout state, 2026-11-20

On 2026-11-20, rebuilt the layout branch as one commit on the published
ordering head `b622931495f0fb3a2242418c82e2fcb152183354`:
`9c8f98cd16289cb0e17b9be9ac587d59a683b285`. The dedicated
`../4.1-schema-layout` worktree is clean. The previous local tip
`4d92bd9501ea8ee00b799eda6761b01614aef630` is retained as
`4.1-schema-layout-before-order`. With explicit approval, pushed the new
head to `jameinel/juju:4.1-schema-layout` with a lease against
`9da8100e161f59ce5a86485e0725db1b8101154d` and verified the remote head.
With separate approval, created draft [juju/juju#23907](https://github.com/juju/juju/pull/23907)
and verified its base, head and [description](pr.md).

The draft PR targets upstream `4.1` while
[schema dependency ordering](../4.1-schema-dependency-order/status.md)
remains open, so reviewers can compare the combined ordering and layout
diff with the primary ordering-only proposal. It is not a request to merge
both PRs as independent changes. The intended sequence is for ordering to
land first, followed by layout; a squash merge may require rebasing layout
onto the resulting commit. Native GitHub stack registration cannot represent
these cross-fork heads.

At this tree all 104 moved assets are exact Git renames of the ordering
parent. Patch discovery sorts unchanged filenames and hashes patch contents,
not paths. On 2026-11-20 a cross-branch dump of the assembled patch statements,
including triggers, was byte-identical: 63 controller and 158 model patches.
The hash implementation is unchanged between the two commits. The PR draft
uses readable directory comparisons and export regeneration for reviewer QA;
those checks alone do not compare assembled patch sequences. `go generate
./domain/schema/...` and `make rebuild-export`
produced no generated changes. SQLFluff 3.0.7 passed the CI glob; `gci`,
scoped `golangci-lint`, repository `txncheck` and `git diff --check` passed.

Race-enabled SQLite and real dqlite suites passed for
`./domain/schema/... ./core/database/... ./domain/agentbinary/...
./domain/modelmigration/... ./generate/ddlgen ./domain/sequence/state
./domain/controllernode/state`. SQLite used `go test -race -p 2 -count=1
-timeout 120s`; dqlite used `make run-go-tests` with the same packages and
test arguments. Race-compiled `domain/sequence/state` tests passed ten
bounded stress runs on each backend. The cumulative-upgrade tests skipped
because no post-patches are registered; full pre-check, live bootstrap and
PostgreSQL execution were not run.

### Previous independent layout state, 2026-11-19

On 2026-11-19 the user authorized takeover by session
`da709086-878a-463e-988a-dd325a2f386f` and chose the existing `dqlite`
directory name. The dedicated `../4.1-schema-layout` worktree and tracking
branch were restored from the existing remote head. The clean local head is
`4d92bd9501ea8ee00b799eda6761b01614aef630`; the remote still points to
`9da8100e161f59ce5a86485e0725db1b8101154d`. No PR exists. The
[PR draft](pr.md) is prepared for review; push and PR creation require
separate approvals.

The follow-up fixes the SQL CI glob: the prior command returned exit 2
because it did not match the relocated directories. SQLFluff 3.0.7 with
the updated glob passed all 31 controller and 38 model SQL files. The
changed upstream agent-version SQL also passed SQLFluff separately.
`git diff --check` passed.

The current upstream `4.1` head was
`59dcd6d951814fa098a11ca3be103314bb6894e8`, 111 commits beyond the
layout branch's base. A read-only Git merge-tree assessment of that head
with `4d92bd9501` was clean, including the upstream modification to
`model/sql/0027-agent-version.sql`. The merged tree has not been built or
tested; earlier Go validation below applies only to `9da8100e16`. Refresh
the upstream and PR state before publication, and verify CI on the actual
merge result. No rebase or new push was performed.

The independent [schema dependency-order PR](../4.1-schema-dependency-order/status.md)
also renumbers and rearranges these files. Its draft references the existing
layout comparison, but neither PR incorporates the other. Reconcile the
two changes at integration. The PostgreSQL test worktree remains untouched.

### Previous state, 2026-11-12

Owner/session: `0ec926e6-3858-4f43-bc9c-658024127e88`, assigned by the user
on 2026-11-12. Local branch `4.1-schema-layout` and worktree
`../4.1-schema-layout` were created from refreshed upstream `4.1`, base
`b36eefc4b34badcdef972c859e96ccb974c592e2`.

Local commit: `9da8100e161f59ce5a86485e0725db1b8101154d`
(`refactor(schema): move dqlite ddl under domain/schema/dqlite`).
The worktree is clean. The existing dirty harness work was preserved and
fast-forwarded onto this commit without a stash, reset or history rewrite.

The user explicitly approved the four exact branch-head pushes on 2026-11-12.
This head was pushed atomically with the other three to `jameinel/juju` and
verified with `git ls-remote`. No PR creation or further publication is
authorized.

## Approved scope and boundaries

Move `domain/schema/controller` and `domain/schema/model` under
`domain/schema/dqlite`. Update live imports, embeds, generation destinations,
schema-file discovery, release-DDL output paths, CI filters and references.
Preserve schema contents, patch ordering, hashes and public APIs.

Schema rigor is a first-class architectural concern. The PostgreSQL schema
will sit beside dqlite under `domain/schema/postgresql`, not inside a testing
directory. PostgreSQL runtime support is still outside this work.

This branch contains only the mechanical relocation. The SQL conversion
generator, PostgreSQL output, manual translation overrides, driver and
environment selection belong on the subsequent infrastructure branch.
Use PoC commit `11c1c182dd` as the source for the move-only patch, not the
PoC branch as the base.

## Acceptance evidence (2026-11-12)

- All 100 relocated files match their upstream Git blobs byte for byte,
  before and after `go generate ./domain/schema/...`. The final commit has
  100 exact renames plus path/documentation wiring (114 files, +61/-57).
- No live tracked reference to the old asset paths remains. Historical
  generated `.ddl` comments were excluded deliberately and kept unchanged.
- Race-enabled SQLite and real dqlite runs passed for:
  `./domain/schema/... ./core/database/... ./domain/agentbinary/...`
  `./domain/modelmigration/... ./generate/ddlgen ./domain/sequence/state`
  `./domain/controllernode/state`.
  SQLite used `go test -race -p 2 -count=1 -timeout 120s`; dqlite used
  `make run-go-tests` with the same `TEST_PACKAGES` and `TEST_ARGS`.
- The schema suites exercised fresh/idempotent/current cumulative behavior.
  The selected state consumers exercised both model and controller databases.
  No new skips or assertion changes were added.
- Race-compiled `domain/sequence/state` binaries ran `TestStateSuite`
  through bounded stress on both backends: `-p 2 -count 10 -timeout 30s`
  under an outer 35-second timeout, ten runs each, zero failures.
- Scoped `golangci-lint` reported zero issues; repository `txncheck` passed.
  `gci` covered all changed non-generated Go wiring, `gofmt` and
  `git diff --check` passed. IDE build succeeded with limited diagnostics;
  CLI compilation is the meaningful build evidence for ignored worktrees.

Logs are in session `0ec926e6-3858-4f43-bc9c-658024127e88`'s `files/`
directory (`schema-layout-*.log`). No PostgreSQL execution was claimed.

## Next actions

1. Check CI at `57fb7bba0f`. "Export Version" failed at `c4dc482eb9`; it is not
   a required check and also fails on other PRs.
2. With approval, request a human reviewer.
3. After the combined change lands, reconcile dependent PostgreSQL work.
