Constraint tags, spaces and zones are ordered lists. The Terraform provider
treats a reordered list as drift, so juju/juju#22119 made application
constraints return values in insertion order. It did that by sorting on
SQLite's `rowid`. That value is implicit: it is not part of the schema, is not
exported, and is not guaranteed to stay the same.

Other reads had no defined order:

- Model constraints were read without `ORDER BY`.
- Machine constraints returned spaces in random map order.
- The provisioner used whatever row order the database returned. It could
  also repeat a space once for each tag and zone combination.

`constraint_tag`, `constraint_space` and `constraint_zone` now have an
`array_index` column that stores each value's position. It is unique within a
constraint. The application, machine and model writers set it from the input
order, and the reads above sort by it, except as noted below. Deleting a space
can leave a gap, which does not affect the order.

The machine reader still sorts tags and zones by name, as before. The
provisioner now receives each space once.

The base schema files are edited directly because 4.2 is unreleased. Models
from 4.1 are imported into a new database. Their payloads have no position, so
the 4.1 to 4.2 transform numbers each constraint's values in the order
received. The 4.1 export format does not change. The 4.2 export, import and
recovery code is regenerated from the schema.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

Use a development host with LXD configured and access to Charmhub. From this
branch, build Juju and bootstrap a disposable controller:

```sh
make install
export PATH="$(go env GOPATH)/bin:$PATH"
juju bootstrap lxd x31-qa --build-agent --build-snap
juju add-model -c x31-qa order
juju deploy -m x31-qa:order ubuntu
```

Set lists that are not in alphabetical order, then read them back. LXD does
not support tags, so a warning about them is expected. The constraints apply
only to machines added later, so the zones do not need to exist:

```sh
juju set-constraints -m x31-qa:order ubuntu tags=zzz,aaa,mmm zones=z3,z1,z2
juju constraints -m x31-qa:order ubuntu
juju set-model-constraints -m x31-qa:order tags=zzz,aaa,mmm zones=z3,z1,z2
juju model-constraints -m x31-qa:order
```

Both reads should show `tags=zzz,aaa,mmm` and `zones=z3,z1,z2`. Replace the
application's lists with a different order:

```sh
juju set-constraints -m x31-qa:order ubuntu tags=mmm,zzz,aaa zones=z2,z3,z1
juju constraints -m x31-qa:order ubuntu
```

The output should show `tags=mmm,zzz,aaa` and `zones=z2,z3,z1`.

To check migration, use a 4.1 client to bootstrap a source controller, and
set constraints there:

```sh
juju bootstrap lxd x31-src41
juju add-model -c x31-src41 moveme
juju deploy -m x31-src41:moveme ubuntu
juju set-constraints -m x31-src41:moveme ubuntu tags=zzz,aaa,mmm zones=z3,z1,z2
```

When the unit is active, migrate with the client built from this branch:

```sh
juju migrate x31-src41:moveme x31-qa
juju constraints -m x31-qa:moveme ubuntu
```

When the migration finishes, the order should still be `tags=zzz,aaa,mmm` and
`zones=z3,z1,z2`. Destroy the controllers when finished:

```sh
juju destroy-controller x31-qa --destroy-all-models --no-prompt
juju destroy-controller x31-src41 --destroy-all-models --no-prompt
```

## Documentation changes

None. Command syntax and API types do not change.

## Links

**Related:** juju/juju#22119, juju/juju#22017.

~**Jira card:**~
