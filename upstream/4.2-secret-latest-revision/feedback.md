# Review: select the latest secret revision explicitly

Reviewed `4.2-secret-latest-revision` at `a198b998b2` against `a6056f4a69`.
The [branch record](../4.1-secret-latest-revision/status.md) and
[PR draft](../4.1-secret-latest-revision/pr.md) retain their original paths.

**Verdict:** The revision selection looks correct for normal Juju data.
Please address S1 before proposing the PR. S2 is an assumption to confirm,
not a request for a schema change.

## S1. Avoid adding a second dynamically assembled owner selection

`domain/secret/state/state.go:1915-1932,1965-1983` builds two parallel lists:
`ownedSecrets` for the aggregate and `ownerParts` for the result. Both
describe the same set of owners. A future change to just one can silently
drop a secret. The new `fmt.Sprintf` and the `revisionFilter` splice at
lines 3961-3972 also extend dynamic SQL despite `domain/AGENTS.md` requiring
static query shapes. The draft says the patch only keeps existing assembly.

Use one owner selection for both steps. For example, define `owners` once
for each supported shape, restrict the aggregate to IDs from `owners`, then
join `owners AS so` for the projected fields. Keep the restriction **inside**
the aggregate: computing the maximum for every secret would undo the
measured improvement. For expiry, keep the optional UUID restriction before
`MAX`, not on the winning row afterward.

Please distinguish new assembly from inherited code in the response. If
fully static variants would require a disproportionate rewrite, explain the
remaining exception and get agreement rather than broadening this into a
rewrite of all secret queries. Recheck app-only, unit-only, combined and
UUID-filtered cases on SQLite and dqlite after any change.

## S2. Confirm the one-owner invariant

`idx_secret_revision_secret_id_revision` guarantees one winning **revision**,
not one final row. In `domain/schema/model/sql/0012-secret.sql:166-213,356-406`,
the application and unit owner keys include the owner UUID, and
`v_secret_owner` uses `UNION ALL`. In an in-memory SQLite model schema I
inserted two application owners for one secret with revisions 1 and 2.
Foreign-key checks passed. The old grouped metadata query returned one
arbitrary owner; the new join returned two rows for revision 2.
`getSecretBySecretID` would reject that as "multiple secrets found", and
listings could repeat the secret.

I found no normal writer producing that state: creation inserts a new
secret, `ImportSecretWithRevisions` selects one owner kind, and label updates
reuse the owner. If that is the supported invariant, say so in the response
and leave the SQL alone. If a supported import can create multiple owners,
add a fixture for that path and agree on its semantics. Do not restore an
arbitrary owner with `GROUP BY` or `LIMIT 1`.

## What to keep

The out-of-order revisions and decreasing expiry times distinguish revision
order from insertion and expiry order. The metadata lookup correctly returns
no expiry for revision 3 when only 1 and 2 expire; the watcher returns 2, or
1 when restricted to 1 and 3. The hook test checks the actual UUID written.
These are useful behavior guards even though SQLite's single-`MAX` rule also
lets the original queries pass.

One small draft correction: `GROUP BY` never guaranteed result order. Say
the explicit `ORDER BY` preserves the **observed** ID order. For live QA,
quote `"$uri"`; plain `juju exec` combines task stdout and stderr
(`cmd/juju/action/exec.go:250-293`). If the unit emits diagnostics, use
`juju_exec_output` from `tests/includes/exec.sh` with Bash and `yq` to capture
only the URI.
