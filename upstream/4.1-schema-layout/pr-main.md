SQLite accepts schema definitions that refer to objects created later. Order
the controller and model definitions so foreign-key targets and their keys,
view sources, and trigger dependencies exist before their consumers. Split
shared prerequisites where whole-file ordering cannot satisfy the dependency
graph. Preserve the schema definitions, seed data, and generated triggers.

Keep views in the files that own their tables unless they need tables created
later. For example, `v_machine_is_controller` is in `0210-application.sql`
because it needs `application_controller`.

Give each base patch a distinct numeric position, leaving gaps for future
insertions where schema evolution permits. Add a guard that checks dependency
order within and across patches using SQLite's schema metadata and resolver.

Move the SQL patches and trigger packages under `domain/schema/dqlite` and
update imports, embeds, generation destinations, release-DDL output paths,
workflows, and documentation. This makes the existing dialect explicit so a
PostgreSQL schema can sit alongside it. The dqlite schema is also used by the
SQLite test backend. This change does not add PostgreSQL support.

Reordering and relocation are separate commits, so they can be reviewed
separately. The relocation commit moves the SQL and trigger files unchanged
and updates the paths that refer to them.

Update the merge-forward skill to remove stale release-DDL snapshots from both
the old and the new directories, because release branches keep the old layout.

Reordering changes the 4.2 base-schema hash chains. Databases created from an
earlier 4.2 prerelease schema cannot upgrade in place across this change.
Moving models across minor versions uses migration to a newly bootstrapped
controller; historical release DDL is unchanged.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~Integration tests, with comments saying what you're testing~
- [x] `doc.go` added or updated in changed packages

## QA steps

Use Bash, an initialized LXD installation, Go, snapcraft, and Juju's build
dependencies, including the SQLite development library.

From a clone of `juju/juju`, fetch this pull request and check out the change
and the `main` commit it is based on:

```sh
export ORIGINAL="$PWD"
export QA_ROOT="$(mktemp -d)"
git fetch --no-tags https://github.com/juju/juju.git \
  main:refs/qa/main pull/23907/head:refs/qa/23907
git worktree add --detach "$QA_ROOT/before" \
  "$(git merge-base refs/qa/main refs/qa/23907)"
git worktree add --detach "$QA_ROOT/after" refs/qa/23907
```

Select the baseline:

```sh
export SOURCE="$QA_ROOT/before"
export CONTROLLER=schema-order-before
```

Build the controller snap and the client, then bootstrap a controller, create
a model, and deploy a workload:

```sh
cd "$SOURCE"
export GOBIN="$QA_ROOT/$CONTROLLER-bin"
mkdir -p "$GOBIN"
make jujud-snap-build
make juju jujuagentd jujuc
"$GOBIN/juju" bootstrap lxd "$CONTROLLER" \
  --controller-snap-path "$(ls "$PWD"/_build/snap/jujud_*.snap)"
"$GOBIN/juju" add-model -c "$CONTROLLER" qa
"$GOBIN/juju" deploy -m "$CONTROLLER:qa" ubuntu-lite
"$GOBIN/juju" status -m "$CONTROLLER:qa"
```

Expect bootstrap and model creation to succeed. Repeat the status command
until `ubuntu-lite/0` is active and idle.

`juju ssh` needs a public key in the controller model. Add the client's own
key, adjusting the path if you set `JUJU_DATA`:

```sh
"$GOBIN/juju" add-ssh-key -m "$CONTROLLER:controller" \
  "$(cat ~/.local/share/juju/ssh/juju_id_*.pub)"
```

Capture the actual controller and model database schemas:

```sh
"$GOBIN/juju" ssh -m "$CONTROLLER:controller" 0 bash > "$QA_ROOT/$CONTROLLER.schema" <<'REMOTE'
sudo snap run jujud.db-repl <<'SQL'
SELECT 'CONTROLLER DATABASE' AS database_name;
SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_stat*' ORDER BY type, name;
.switch model-qa
SELECT 'MODEL DATABASE' AS database_name;
SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_stat*' ORDER BY type, name;
.exit
SQL
REMOTE
```

The REPL prints its banner on the terminal, and `agent should be terminated`
when it exits; both are expected. Check that the capture contains both
sections: the controller section includes `v_model_all`, and the model section
includes `v_model_metrics`.

```sh
grep -cE 'CREATE VIEW (v_model_all|v_model_metrics) ' "$QA_ROOT/$CONTROLLER.schema"
```

Expect `2`.

Select the patched checkout and repeat the build, bootstrap, deployment, key
and capture commands above:

```sh
export SOURCE="$QA_ROOT/after"
export CONTROLLER=schema-order-after
```

Expect the same functional results. Compare the captured schemas:

```sh
diff -u "$QA_ROOT/schema-order-before.schema" "$QA_ROOT/schema-order-after.schema"
```

Expect one changed line: trailing whitespace removed from a comment in
`v_secret_permission`. The comparison sorts objects by type and name; it
excludes SQLite statistics tables and does not compare runtime data or patch
hashes. Investigate any other schema difference.

In the patched checkout, regenerate the triggers and exported schema:

```sh
cd "$QA_ROOT/after"
go generate ./domain/schema/...
make rebuild-export
git diff --exit-code
test ! -d domain/schema/controller
test ! -d domain/schema/model
```

Expect no generated-content changes and no recreated old directories.

Destroy the QA controllers and remove the temporary checkouts:

```sh
"$GOBIN/juju" destroy-controller schema-order-after --destroy-all-models --no-prompt
"$GOBIN/juju" destroy-controller schema-order-before --destroy-all-models --no-prompt
cd "$ORIGINAL"
git worktree remove --force "$QA_ROOT/before"
git worktree remove --force "$QA_ROOT/after"
git update-ref -d refs/qa/main
git update-ref -d refs/qa/23907
```

## Documentation changes

Update schema package documentation, schema agent guidance, the merge-forward
skill, and path references. There are no CLI or API workflow changes.

## Links

Related: #23890.

~Issue: no issue reference.~

~Jira card: not applicable.~
