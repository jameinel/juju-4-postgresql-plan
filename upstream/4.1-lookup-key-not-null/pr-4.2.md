SQLite permits NULL in an `INT PRIMARY KEY` unless the column explicitly
declares `NOT NULL`. These lookup IDs are supplied explicitly, but 49 model
tables and 17 controller tables accepted NULL and generated nullable export
IDs.

Declare those keys `INT PRIMARY KEY NOT NULL` and regenerate the 4.2 export
types. Keep `INTEGER PRIMARY KEY` unchanged: that exact SQLite spelling
aliases the rowid and allocates an ID for a NULL insert. Composite keys and
unrelated nullable attributes are out of scope.

Preserve the released 4.1 export types. Typed 4.1-to-4.2 model conversions
preserve complete lookup rows, accept zero IDs, and reject absent IDs with
table and row context. The 4.0 format proceeds through the 4.1 conversion.
Validate consumed 4.2 YAML IDs before scalar decoding can turn an omitted or
NULL ID into zero. Source changestream lookup rows remain target-local and
excluded from import. Recovery validates raw fields before transactional
replay.

This targets 4.2 on `main`; the released 4.1 schema and export types remain
unchanged. Cross-minor migration imports into a fresh destination schema
rather than changing the source controller's applied schema chain.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [x] [doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages

## QA steps

Use an initialized LXD cloud and four new, disposable controllers. Install
Snapcraft and the branch's build prerequisites. Run from this worktree so
`--build-snap` and `--build-agent` build the controller and agents from this
branch. Set `J40` and `J41` to absolute paths to the released 4.0.17 and
4.1.0 clients; do not rely on the `juju` on `PATH`. These steps have not yet
been run; verify direct 4.0-to-4.2 migration as part of QA.

```sh
make go-build
J40=/absolute/path/to/juju-4.0.17
J41=/absolute/path/to/juju-4.1.0
J42="$PWD/_build/$(go env GOOS)_$(go env GOARCH)/bin/juju"
"$J40" version
"$J41" version
"$J42" version
"$J40" bootstrap lxd lookup40 --agent-version 4.0.17
"$J41" bootstrap lxd lookup41 --agent-version 4.1.0
"$J42" bootstrap lxd lookup42 --build-snap --build-agent
"$J42" bootstrap lxd lookup42b --build-snap --build-agent
```

Confirm the first two clients report 4.0.17 and 4.1.0, the branch client
reports 4.2, and all four controllers become ready.

Create a model on each released controller and deploy the same principal and
subordinate charms used by the model integration suite:

```sh
"$J40" add-model -c lookup40 move40
"$J41" add-model -c lookup41 move41
for model in lookup40:move40 lookup41:move41; do
    "$J42" deploy -m "$model" juju-qa-test qa -n 2 --base ubuntu@20.04
    "$J42" deploy -m "$model" juju-qa-dummy-subordinate helper \
        --base ubuntu@20.04
    "$J42" config -m "$model" helper token=becomegreen
    "$J42" relate -m "$model" helper:juju-info qa:juju-info
    "$J42" add-secret -m "$model" lookup-test value=example
    "$J42" config -m "$model" helper token
    "$J42" show-secret -m "$model" lookup-test --reveal
    "$J42" status -m "$model" --relations
done
```

Wait until both models have two active/idle principal units and their
subordinates have joined the relation. Verify `helper` has the configured
token and the test secret reveals `value: example`.

Migrate each model directly to the branch-built controller. Migration is
asynchronous: wait for `move40` to appear and become active/idle on
`lookup42` before starting `move41`, then wait for it too.

```sh
"$J42" migrate lookup40:move40 lookup42
"$J42" status -m lookup42:move40 --relations
```

Once the first migration completes:

```sh
"$J42" migrate lookup41:move41 lookup42
"$J42" status -m lookup42:move41 --relations
```

For each destination model, verify both principal units and subordinates,
the relation, config, and secret survive. Add a unit and wait for it and
its subordinate to become active/idle:

```sh
for model in lookup42:move40 lookup42:move41; do
    "$J42" config -m "$model" helper token
    "$J42" show-secret -m "$model" lookup-test --reveal
    "$J42" add-unit -m "$model" qa
    "$J42" status -m "$model" --relations
done
```

Exercise the new 4.2 export and decoder by migrating one settled model to
the second branch-built controller:

```sh
"$J42" migrate lookup42:move41 lookup42b
"$J42" status -m lookup42b:move41 --relations
```

Wait for completion and active/idle status, then check:

```sh
"$J42" config -m lookup42b:move41 helper token
"$J42" show-secret -m lookup42b:move41 lookup-test --reveal
```

Confirm the three principal units, their subordinates, relation, config and
secret are intact. Check controller and model logs for the migration period:

```sh
"$J42" debug-log -m lookup42:controller --replay --no-tail
"$J42" debug-log -m lookup42:move40 --replay --no-tail
"$J42" debug-log -m lookup42b:controller --replay --no-tail
"$J42" debug-log -m lookup42b:move41 --replay --no-tail
```

Expect no lookup-ID, payload-decoding, NOT NULL, foreign-key or duplicate
seed errors, and no stalled agents or status updates.

## Documentation changes

Updated schema package documentation to distinguish explicit non-null INT
lookup keys from INTEGER rowid allocation. Normal CLI workflows do not
change. Malformed consumed lookup rows with omitted or NULL IDs are rejected.

## Links

- [SQLite PRIMARY KEY semantics](https://www.sqlite.org/lang_createtable.html#the_primary_key)
- Related, independent composite-key work: juju/juju#23710 and
  juju/juju#23723. When the exposure and lookup changes are integrated,
  regenerate the combined schema and remove the global primary-key guard's
  INT exemption, retaining the single-column INTEGER rowid exemption. Run
  both scoped and global guards.

~Issue: no linked issue.~

~Jira card: no linked Jira card.~
