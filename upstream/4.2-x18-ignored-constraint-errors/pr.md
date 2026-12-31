# fix: avoid committing after ignored constraint errors

Before this change, four idempotent writes ignored a uniqueness error inside
a transaction. SQLite allows the transaction to continue after the failed
statement, but other SQL engines can leave it aborted.

Use `ON CONFLICT DO NOTHING` for net nodes, reboot requests and cloud types.
Preserve the existing cloud-type behavior for conflicts on either the ID or
the type. Check for an existing external user before insertion, and roll
back a raced duplicate before returning success. Other `AddUser` callers
continue to receive the duplicate-user error.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests for idempotency, errors and concurrent creation
- [ ] ~~Integration tests in `tests/`~~; functional QA is described below
- [ ] ~~`doc.go` changes~~; package APIs are unchanged

## QA steps

Use a machine with a configured LXD cloud, Snapcraft and an unused controller
name. The host dqlite development library must match the version pinned in
`snaps/jujud/snapcraft.yaml`. From this branch's checkout, install the
binaries into a temporary directory and build the controller snap locally:

```sh
export GOBIN="$(mktemp -d "$HOME/juju-x18-bin.XXXXXX")"
export PATH="$GOBIN:$PATH"
make go-install
juju bootstrap lxd x18-qa --build-snap
juju add-model model -c x18-qa
```

Check that local-user creation and its duplicate error are unchanged:

```sh
juju add-user -c x18-qa x18-local
juju show-user -c x18-qa x18-local
juju add-user -c x18-qa x18-local
```

The first command should create the user and return an invitation;
`show-user` should display it, and the second `add-user` should report that
the user already exists.

Deploy an application to exercise unit net-node creation:

```sh
juju deploy ubuntu
juju status
```

Wait until `ubuntu/0` is assigned to machine 0, then add a second unit:

```sh
juju add-unit ubuntu --to 0
juju status
```

Wait for both units to become active on machine 0. Machine units share their
machine's net node, so both insertions encounter an existing node. Unit
creation must succeed without network-node errors.

The external-user, reboot-request and test-only cloud-type paths are covered
by state tests; this live QA does not exercise them or force a concurrent
login race. Local-user creation checks a shared `AddUser` contract, not the
external-login path.

Remove the controller and its models after checking:

```sh
juju destroy-controller x18-qa --destroy-all-models --destroy-storage --no-prompt
```

Remove the temporary binary directory when it is no longer needed.

## Documentation changes

None; the public workflows and duplicate-user behavior are unchanged.

## Links

None.
