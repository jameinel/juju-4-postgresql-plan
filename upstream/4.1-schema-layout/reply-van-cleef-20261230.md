Responding to the
[2026-12-04 review](https://github.com/juju/juju/pull/23907#pullrequestreview-6191578747).
The branch has since been rebased onto `main`; the changes below are folded
into the existing commits.

1. **Separate ordering PR:** No change. #23890 was closed in favor of this PR.
   Ordering (`d0718ac4ed`) and relocation (`ace32f21a2`) are separate commits,
   and the relocation contains 111 exact renames plus path updates, so each can
   be reviewed separately. The outdated description text is gone.
2. **`0170-user.sql`:** Fixed by moving the views instead of renaming the file.
   The cloud credential views are in `0060-cloud.sql` and the model views in
   `0080-model.sql`, so `0170-user.sql` contains only user objects.
3. **`0220-unit.sql`:** Fixed. The secret views are in `0140-secret.sql`, and
   `v_model_metrics` is in `0110-workload-core.sql`.
4. **`0200-machine.sql` and `0230-network.sql`:** Fixed. `v_constraint` and
   `v_model_constraint` are in `0160-constraint.sql`.
   `v_machine_is_controller` needs `application_controller`, so it is in
   `0210-application.sql` with that table. Two similar views also moved:
   `v_application_charm_download_info` to `0170-charm.sql` and
   `v_application_endpoint_uuid` to `0210-application.sql`.
5. **Missing-object branches:** Kept, because they are reachable. A missing
   table does fail in `Prepare`, but `json_each` reaches both branches. The
   schema uses no table-valued functions, so the guard rejects them, and a
   comment explains this. The view check also skips `sqlite_` names, matching
   the trigger check. Tests cover both cases for views.
6. **`quoteIdentifier`:** Fixed.
7. **SQLFluff glob:** No change. `.github/.sqlfluff` sets `dialect = sqlite`,
   and a sample PostgreSQL trigger function does not parse with it. Linting for
   a PostgreSQL schema needs its own dialect configuration and should be added
   with those files.
8. **`-package=triggers`:** Fixed. Regeneration produces no changes.

On the architecture notes:

- **Guard placement:** It stays in the tests; `ddlgen` does not need it.
- **Generated columns:** `pragma_table_info` omits them, so the trigger check
  does not assign them. A probe with virtual and stored columns passed.

The assembled controller and model schemas have the same 1,491 objects as
`main`, ignoring comments and whitespace, and the same seed rows apart from a
creation timestamp. Race-enabled tests for the affected packages passed on
SQLite, and a narrower set passed on dqlite. The live bootstrap QA was run
before these changes and was not repeated.
