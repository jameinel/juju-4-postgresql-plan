# refactor(database): use numbered raw sql parameters

Use numbered parameters in raw database queries and test fixtures, including
queries passed through helpers or stored in variables. Number parameters in
first-appearance order so SQLite and dqlite retain their existing binding
behavior while the SQL also has an explicit positional order.

Document that SQLite assigns `$N` names by first appearance rather than by
the number in the name. Keep SQLair input expressions and shipped schema
patch contents unchanged.

Coordinate this change with canonical/sqlair#195, which makes SQLair emit
numbered parameters. Whether a static checker can reliably detect
out-of-order raw parameters remains an open follow-up.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] [Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

This is a mechanical change. Verify that normal model operations behave as
before and do not produce database or watcher errors.

Use a machine with a working LXD cloud and access to Charmhub. From this
checkout, install the binaries into a temporary directory:

```sh
export GOBIN="$(mktemp -d)"
make go-install
"$GOBIN/juju" bootstrap localhost raw-bindings-qa
"$GOBIN/juju" add-model -c raw-bindings-qa placeholder-qa
"$GOBIN/juju" deploy juju-qa-test
"$GOBIN/juju" status
```

Repeat `status` until the application and its first unit are active. Add a
unit and observe status again:

```sh
"$GOBIN/juju" add-unit juju-qa-test
"$GOBIN/juju" status
```

Repeat `status` until both units are active. Expect no database or watcher
errors in the model log:

```sh
"$GOBIN/juju" debug-log --replay --no-tail
```

Remove the disposable controller and temporary binaries:

```sh
"$GOBIN/juju" destroy-controller raw-bindings-qa --destroy-all-models \
  --destroy-storage --no-prompt
rm "$GOBIN/juju" "$GOBIN/jujuagentd" "$GOBIN/jujuc" \
  "$GOBIN/containeragent" "$GOBIN/juju-metadata" "$GOBIN/pebble"
rmdir "$GOBIN"
```

## Documentation changes

Agent guidance describes raw parameter numbering and SQLite's binding order.

## Links

Related SQLair change: https://github.com/canonical/sqlair/pull/195.

Related test assertion rewrite:
[`4.1-raw-sql-placeholders-indirect`](https://github.com/jameinel/juju/tree/4.1-raw-sql-placeholders-indirect).
