SQLite accepts schema definitions that refer to objects created later. Order
the controller and model definitions so foreign-key targets and their keys,
view sources, and trigger dependencies exist before their consumers. Split
shared prerequisites where whole-file ordering cannot satisfy the dependency
graph. Preserve the schema definitions, seed data, and generated triggers.

Give each base patch a distinct numeric position, leaving gaps for future
insertions where schema evolution permits. Add a guard that checks dependency
order within and across patches using SQLite's schema metadata and resolver.

Move the SQL patches and trigger packages under `domain/schema/dqlite` and
update imports, embeds, generation destinations, release-DDL output paths,
workflows, and documentation. This makes the existing dialect explicit so a
PostgreSQL schema can sit alongside it. The dqlite schema is also used by the
SQLite test backend. This change does not add PostgreSQL support.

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

Use Bash, an initialized LXD installation, Go, and Juju's build dependencies,
including the dqlite and musl dependencies in `_deps`. From a checkout
containing this branch, create separate checkouts for the `main` baseline and
the proposed change:

```sh
export ORIGINAL="$PWD"
export DEPS="$PWD/_deps"
export QA_ROOT="$(mktemp -d)"
git worktree add --detach "$QA_ROOT/before" 9997103bac41fbfbd02518017cd1541ac77ced71
git worktree add --detach "$QA_ROOT/after" 4bdc2640813eb4dff5202681b6c95e0e41a199da
ln -s "$DEPS" "$QA_ROOT/before/_deps"
ln -s "$DEPS" "$QA_ROOT/after/_deps"
```

Select the baseline:

```sh
export SOURCE="$QA_ROOT/before"
export CONTROLLER=schema-order-before
```

Build and bootstrap a controller, create a model, and deploy a workload:

```sh
cd "$SOURCE"
export GOBIN="$QA_ROOT/$CONTROLLER-bin"
mkdir -p "$GOBIN"
make go-install
"$GOBIN/juju" bootstrap lxd "$CONTROLLER" --debug
"$GOBIN/juju" add-model -c "$CONTROLLER" qa
"$GOBIN/juju" deploy -m "$CONTROLLER:qa" ubuntu-lite
"$GOBIN/juju" status -m "$CONTROLLER:qa"
```

Bootstrap must report `No packaged binary found, preparing local Juju agent
binary` and identify `$GOBIN/jujuagentd` as the agent to upload. If it selects
a packaged agent instead, stop: that controller would not test the intended
build. Expect bootstrap and model creation to succeed and `ubuntu-lite/0` to
reach active status.

Capture the actual controller and model database schemas:

```sh
"$GOBIN/juju" ssh -m "$CONTROLLER:controller" 0 bash > "$QA_ROOT/$CONTROLLER.schema" <<'REMOTE'
. /etc/profile.d/juju-introspection.sh
juju_db_repl <<'SQL'
SELECT 'CONTROLLER DATABASE' AS database_name;
SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_stat*' ORDER BY type, name;
.switch model-qa
SELECT 'MODEL DATABASE' AS database_name;
SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_stat*' ORDER BY type, name;
.exit
SQL
REMOTE
```

Check that the capture contains both sections: the controller section includes
`v_model_all`, and the model section includes `v_model_metrics`. Check the
REPL output for errors.

Select the patched checkout and repeat the build, bootstrap, deployment, and
capture commands above:

```sh
export SOURCE="$QA_ROOT/after"
export CONTROLLER=schema-order-after
```

Expect the same functional results. Compare the captured schemas:

```sh
diff -u "$QA_ROOT/schema-order-before.schema" "$QA_ROOT/schema-order-after.schema"
```

Expect only the removal of trailing whitespace from the
`v_secret_permission` comment. The comparison sorts objects by type and name;
it excludes SQLite statistics tables and does not compare runtime data or
patch hashes. Investigate any other schema difference.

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

Destroy the QA controllers and remove the temporary worktrees:

```sh
"$GOBIN/juju" destroy-controller schema-order-after --destroy-all-models --no-prompt
"$GOBIN/juju" destroy-controller schema-order-before --destroy-all-models --no-prompt
cd "$ORIGINAL"
git worktree remove "$QA_ROOT/before"
git worktree remove "$QA_ROOT/after"
```

## Documentation changes

Update schema package documentation, schema agent guidance, and path
references. There are no CLI or API workflow changes.

## Links

Related: #23890.

~Issue: no issue reference.~

~Jira card: not applicable.~
