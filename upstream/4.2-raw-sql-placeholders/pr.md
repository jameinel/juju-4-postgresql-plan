# refactor(database): number raw sql parameters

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
package-local forwarding helpers. It reports anonymous and out-of-order
parameters and, where bind forwarding is known, mismatched argument counts
for queries containing `$N`. Dynamic queries and indirect callers may be
missed; the checker is not a full SQL dialect parser.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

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

Exercise the checker against a deliberately invalid raw query:

```sh
qa_dir="$(mktemp -d)"
printf 'package sample\nfunc f(tx any) { tx.Exec("SELECT ?, $2", 1, 2) }\n' > "$qa_dir/bad.go"
go run ./scripts/sqlplaceholdercheck "$qa_dir/bad.go"
```

Expect a nonzero exit and findings for the anonymous placeholder and `$2`
appearing before `$1`. Replace the fixture with a query whose bind count is
incorrect:

```sh
printf 'package sample\nfunc f(tx any) { tx.Exec("SELECT $1, $2", 1) }\n' > "$qa_dir/bad.go"
go run ./scripts/sqlplaceholdercheck "$qa_dir/bad.go"
```

Expect a nonzero exit and a finding that two distinct parameters have only
one bind argument. Remove the fixture and disposable controller:

```sh
rm "$qa_dir/bad.go"
rmdir "$qa_dir"
"$GOBIN/juju" destroy-controller raw-bindings-qa --destroy-all-models \
  --destroy-storage --no-prompt
```

## Documentation changes

The checker package documentation explains raw parameter numbering, SQLite's
binding order, supported ignore directives, and analysis limitations. Nested
checker-specific agent guidance records maintenance rules.

## Links

Related SQLair change: https://github.com/canonical/sqlair/pull/195.

Related 4.1 proposals: https://github.com/juju/juju/pull/24051 and
https://github.com/juju/juju/pull/24052.
