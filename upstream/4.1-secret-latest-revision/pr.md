Queries that read a secret's latest revision selected ungrouped columns, such
as the revision UUID and expiry, beside `MAX(revision)`. SQLite takes those
columns from the row holding the maximum, but only as a special case for a
query with a single `MAX` or `MIN`. Standard SQL does not define which row
they come from, and adding another aggregate could silently pair the latest
revision number with another revision's data.

Find the latest revision number for each secret in a CTE, then join back to
`secret_revision` on its unique `(secret_id, revision)` key. This covers
secret updates, rotation and expiry lookups, secret listings, expiry changes,
and secret updates made when a hook commits.

The results are intended to stay the same:

- Expiry changes still report the latest revision that has an expiry, which
  is not necessarily the secret's latest revision.
- Secrets are still listed by ID. This was the observed order, but `GROUP BY`
  did not guarantee it; the listings now use `ORDER BY`.
- Revision listings are now explicitly ordered by revision number.

When listing charm secrets and their expiry changes, aggregate only the
revisions of secrets owned by the requested applications and units. Agents
list their secrets often, so that should not scan every revision in the model.

These two paths previously assembled their SQL from fragments, because the
query depends on which kinds of owner are requested and, for expiry changes,
on whether specific revisions are. An empty list cannot simply be passed
through: `IN ()` is not portable SQL, and an empty revision list means all
revisions, not none.

Use a static query for each case instead, as `domain/AGENTS.md` advises: two
for the listing (applications and units) and four for expiry changes (each
kind of owner, with and without specific revisions). When applications and
units are both requested, run both queries in one transaction and combine the
results, which avoids further queries for the combination.

This is a trade-off rather than a clear win. Each query can be read and tested
as written, but the variants are nearly identical and must be kept in step. A
dynamically built query would keep the shared SQL in one place, and this may be
a reasonable case for an exception to the guidance if the duplication proves
harder to maintain.

The schema is unchanged. The queries rely on each secret having one owner.
Juju's writers maintain this, but the schema does not enforce it.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

These steps check that a secret with several revisions reports and updates its
latest one. Use a machine with LXD, Snapcraft, the matching host dqlite
development libraries and Charmhub access.

Install Juju from this checkout into a temporary directory and bootstrap a
disposable controller. The changed queries run in the controller, so
`--build-snap` is needed; without it, bootstrap installs the published
controller snap:

```sh
export GOBIN="$(mktemp -d)"
export PATH="$GOBIN:$PATH"
make go-install
juju bootstrap localhost secret-qa --build-snap
juju add-model secrets
juju deploy juju-qa-dummy-source
juju status
```

Wait until the `dummy-source/0` agent is idle; its workload does not become
active without further configuration. Create a unit-owned secret, add a second
revision with a later expiry, then change only the expiry:

```sh
uri=$(juju exec --unit dummy-source/0 -- secret-add --owner unit --expire 24h value=1)
juju exec --unit dummy-source/0 -- secret-set "$uri" --expire 48h value=2
juju exec --unit dummy-source/0 -- secret-set "$uri" --expire 72h
juju show-secret "$uri" --revisions
```

Expect:

- Owner `dummy-source/0`.
- `revision: 2` and a top-level `expires` about 72 hours from now.
- Revisions listed in order: 1, expiring in about 24 hours, then 2, expiring
  in about 72 hours.

Repeat with an application-owned secret. Expect the same result, with owner
`dummy-source`:

```sh
uri=$(juju exec --unit dummy-source/0 -- secret-add --owner application --expire 24h value=1)
juju exec --unit dummy-source/0 -- secret-set "$uri" --expire 48h value=2
juju exec --unit dummy-source/0 -- secret-set "$uri" --expire 72h
juju show-secret "$uri" --revisions
```

List the secrets from the client and from the unit. Expect both secrets once
each, with the client reporting revision 2 for both:

```sh
juju secrets
juju exec --unit dummy-source/0 -- secret-ids
```

Check that the log has no database or secret errors, then clean up:

```sh
juju debug-log --replay --no-tail
juju destroy-controller secret-qa --destroy-all-models --destroy-storage --no-prompt
```

## Documentation changes

None. There is no user-facing change.
