# fix(access): select typed latest user login

Base: `juju/juju:main`  
Head: `jameinel/juju:4.2-x16-user-last-login`

The controller's user login view selects an ungrouped timestamp alongside
`MAX(time)`. SQLite permits that projection, but it is not valid grouped SQL.
Selecting `MAX(time)` as the login directly also loses SQLite's timestamp
scan type.

Select each user's latest `time` with a correlated `ORDER BY ... LIMIT 1`
subquery. This keeps the column's timestamp type and returns one row per user,
even when logins on different models have the same time. It also lets SQLite
look up one user through the existing `(user_uuid, time)` index, instead of
building the view for every user first.

The view now includes users who have never logged in, with a NULL login. Its
consumers already left join it, so their results do not change.

SQLite stores and orders these timestamps as text, which matches time order
only when they share a UTC offset. Juju 4.0.0 to 4.0.2 recorded logins in the
controller's local time zone, and imports store the value they are given.
Convert last login times to UTC in the state writer, so that both logins and
imported values are ordered correctly.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~Integration tests: no integration test changes~
- [ ] ~doc.go: no package documentation changes~

## QA steps

There is no intended user-visible change for logins already recorded in UTC.
`TestUserStateSuite/TestUserLastLoginAcrossModels` checks users without
logins, distinct times, tied latest times and mixed UTC offsets through all
three user readers. `TestControllerSuite/TestRoundTripPreservesUserLastLogin`
checks the last login after a controller export and restore.

```bash
go test -count=1 ./domain/access/state \
  -run 'TestUserStateSuite/TestUserLastLoginAcrossModels'
go test -count=1 ./domain/recovery/state \
  -run 'TestControllerSuite/TestRoundTripPreservesUserLastLogin'
```

Both commands should pass. Add `-tags dqlite,libsqlite3` to run them on
dqlite.

## Documentation changes

No user-facing workflow changes.

## Links

The view and its `MAX(time)` workaround were added in juju/juju#17332, and its
index in juju/juju#22949. juju/juju#21773 made ordinary logins use UTC.

Related latest-row fixes for ungrouped aggregate projections:
juju/juju#23691 and juju/juju#23730.
