Use numbered parameters in raw database queries and test fixtures, including
queries passed through helpers and stored in variables. Number them in order
of first appearance so SQLite and dqlite retain their existing binding
behavior and the SQL also has explicit positional order.

SQLite binds `$N` names by first appearance, not by the number in the name.
Repeated names share a binding. Leave SQLair expressions and shipped schema
patch contents unchanged.

Replace the removal cascade tests' dynamically constructed `IN` assertions
with per-entity life checks, and number the dynamically assembled parameters
in the dqlite benchmark.

Run a lightweight static check alongside txncheck. It checks statically
resolvable queries at database/sql sinks, schema patches, and inferred
package-local forwarding helpers, including helpers promoted through
same-package embedded types. Queries may be constants from any file in the
package. It reports anonymous and out-of-order parameters, SQLite parameter
names other than `$N` (such as `:name` and `$1a`) and, where bind forwarding
is known, mismatched argument counts for queries containing `$N`.

The checker also rejects parameters in a query containing several statements.
SQLite and dqlite restart numbering for each statement and give it the next
unused arguments, so in `INSERT ... ($1); INSERT ... ($1)` the two `$1`s are
different values. If arguments run out, dqlite binds NULL without an error.
pgx rejects such batches by default, and its simple protocol gives `$1` the
same value throughout. Use a separate call for each statement. Batches without
parameters are still accepted.

Dynamic queries, indirect callers and promoted helpers called on local
variables may be missed; the checker is not a full SQL dialect parser. Sink
selection is syntactic, so unrelated methods with database-style names,
including `sql.Stmt.Exec`, can produce false positives. A
`// sqlplaceholdercheck:ignore <reason>` comment suppresses a finding.
`Prepare` and `PrepareContext` are checked only at their database/sql
argument counts.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [x] [doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages

## QA steps

The runtime SQL changes are intended to be a no-op. The controller steps
below are a basic bootstrap and deployment smoke test: expect normal model
operations and no database or watcher errors. The checker steps separately
exercise the new static analysis.

Use a machine with LXD, Snapcraft, the matching host dqlite development
libraries, Charmhub access and a controller charm compatible with the 4.2
controller snap's base. The repository's bootstrap smoke test documents a
controller-charm availability problem for an earlier channel/base combination;
a bootstrap blocked by a missing compatible charm does not complete this QA.

From this checkout, build the client and bootstrap a disposable controller.
`--build-snap` builds the controller from this checkout; `--build-agent` builds
the machine agent from it:

```sh
export GOBIN="$(mktemp -d)"
make juju
"$GOBIN/juju" bootstrap localhost raw-bindings-qa --build-snap --build-agent
"$GOBIN/juju" add-model -c raw-bindings-qa placeholder-qa
"$GOBIN/juju" deploy -m raw-bindings-qa:placeholder-qa juju-qa-test
"$GOBIN/juju" status -m raw-bindings-qa:placeholder-qa
```

Wait until the application and its first unit are active. Add a unit and wait
until both units are active:

```sh
"$GOBIN/juju" add-unit -m raw-bindings-qa:placeholder-qa juju-qa-test
"$GOBIN/juju" status -m raw-bindings-qa:placeholder-qa
```

Remove the added unit and wait until only the original unit remains. Check
that the model log contains no database or watcher errors:

```sh
"$GOBIN/juju" remove-unit -m raw-bindings-qa:placeholder-qa juju-qa-test/1
"$GOBIN/juju" status -m raw-bindings-qa:placeholder-qa
"$GOBIN/juju" debug-log -m raw-bindings-qa:placeholder-qa --replay --no-tail
```

Run the checker against the checkout. Expect no findings and exit status 0:

```sh
go run ./scripts/sqlplaceholdercheck "$PWD"
```

Exercise an invalid query forwarded through an embedded helper:

```sh
qa_dir="$(mktemp -d)"
cat > "$qa_dir/query.go" <<'EOF'
package sample

import "database/sql"

type base struct{ db *sql.DB }
type suite struct{ base }

func (s *base) exec(query string, args ...any) {
	s.db.Exec(query, args...)
}

func (s *suite) run() {
	s.exec("SELECT ?, $2", 1, 2)
}
EOF
go run ./scripts/sqlplaceholdercheck "$qa_dir/query.go"
```

Expect a nonzero exit and findings for the anonymous placeholder and `$2`
appearing before `$1`. Replace the fixture with a query whose bind count is
incorrect:

```sh
printf 'package sample\nimport "database/sql"\nfunc f(db *sql.DB) { db.Exec("SELECT $1, $2", 1) }\n' > "$qa_dir/query.go"
go run ./scripts/sqlplaceholdercheck "$qa_dir/query.go"
```

Expect a nonzero exit and a finding that two distinct parameters have only
one bind argument. Replace it with a parameterized batch and an unsupported
parameter name:

```sh
printf 'package sample\nimport "database/sql"\nfunc f(db *sql.DB) {\n\tdb.Exec("INSERT INTO t VALUES ($1); INSERT INTO t VALUES ($1)", 11, 22)\n\tdb.Exec("SELECT :name, $1", 1, 2)\n}\n' > "$qa_dir/query.go"
go run ./scripts/sqlplaceholdercheck "$qa_dir/query.go"
```

Expect a nonzero exit, a finding for multiple statements with parameters on
line 4, and a finding for the unsupported parameter `:name` on line 5. Replace
it with a valid query and ordinary non-SQL text:

```sh
printf 'package sample\nimport ("database/sql"; "fmt")\nfunc f(db *sql.DB) { db.Exec("SELECT $1, $2", 1, 2); fmt.Println("Select a cloud?") }\n' > "$qa_dir/query.go"
go run ./scripts/sqlplaceholdercheck "$qa_dir/query.go"
```

Expect no findings and exit status 0. Remove the fixture and disposable
controller:

```sh
rm "$qa_dir/query.go"
rmdir "$qa_dir"
"$GOBIN/juju" destroy-controller raw-bindings-qa --destroy-all-models \
  --destroy-storage --no-prompt
```

## Documentation changes

The checker package documentation explains raw parameter numbering, SQLite's
binding order, the multi-statement rule, supported ignore directives, and
analysis limitations. Nested
checker-specific agent guidance records maintenance rules.

## Links

Related SQLair change: https://github.com/canonical/sqlair/pull/195.

Related 4.1 proposals: https://github.com/juju/juju/pull/24051 and
https://github.com/juju/juju/pull/24052.
