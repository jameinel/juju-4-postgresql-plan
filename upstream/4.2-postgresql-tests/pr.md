# feat(database): run database tests on PostgreSQL

SQLite accepts SQL that other databases reject, such as joins without a
condition, columns that are neither grouped nor aggregated, and values of the
wrong type. Some of these queries are only unportable, but others return an
arbitrary row. PostgreSQL rejects them, so running the domain tests on it
finds defects that SQLite and dqlite hide.

Let the shared database suites run on PostgreSQL when
`JUJU_TEST_DATABASE=postgresql` is set. Without it, tests use SQLite or dqlite
as before, chosen by the build tags. Controllers still support only dqlite.

**Schema.** `generate/pgschemagen` translates the dqlite schema, including its
triggers, to checked-in PostgreSQL files. A change to the dqlite schema must
now include the output of `go generate ./domain/schema`; an ordinary unit test
fails if it does not. Seven patches need a manual correction, because the
dqlite SQL is not valid or not equivalent in PostgreSQL. Each correction
records its reason and when to remove it, and generation fails once the dqlite
schema no longer needs it. The dqlite patches and their hashes are unchanged.

**Test databases.** Each test database is a separate PostgreSQL schema, so
several test runs can share a server. Each test process holds a server lock
that identifies its schemas. If the process dies, the server releases the lock
and the next test process drops them. The harness also limits how many schemas
are created or dropped at once, because each one takes thousands of the
server's locks. Suites that test dqlite itself, or SQLite's own schemas and
catalog, stay on the compiled backend.

**Known failures.** About a third of the tests that use these suites fail on
PostgreSQL, because of queries and test data that are valid only on SQLite.
They are not skipped. `scripts/pgknownfailures` groups the failures by known
cause, says how to fix each one, and exits with status 1 if a test fails for
another reason. The queries are fixed separately.

**Production code.** Three changes affect production code:

- The database error helpers also recognize PostgreSQL errors. This links
  pgx's `pgconn` package into the `juju` client, which grows by 70 KB.
- The schema package can apply patches to PostgreSQL. SQLite and dqlite run
  the same statements as before. Schema errors now keep the driver's error, so
  a lock error while recording a schema version is retried.
- A change stream that stops during a read no longer reports a failure if the
  cancellation is wrapped in another error. PostgreSQL retries return such an
  error; no case on dqlite is known.

The test driver rewrites Juju's `?` placeholders to PostgreSQL's numbered
form. That can go once juju/juju#24054 and canonical/sqlair#195 land.

This change builds on juju/juju#23907, which moves the dqlite schema to its own
directory. The commits can be reviewed one at a time. Most of the added lines
are the generated files in `domain/schema/postgresql`.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~Integration tests, with comments saying what you're testing~
- [x] `doc.go` added or updated in changed packages

## QA steps

Use Go, `psql`, and a PostgreSQL 16 database that you can discard. The role
needs permission to create schemas in it. Set the connection URL without
writing it to the shell history:

```sh
read -rs JUJU_TEST_POSTGRESQL_URL && export JUJU_TEST_POSTGRESQL_URL
```

Confirm that tests still use SQLite by default, although the URL is set. Both
packages pass:

```sh
go test -count=1 ./domain/schema ./domain/blockdevice/state
```

Apply the generated schemas and compare them with the dqlite schemas.
`TestController` and `TestModel` pass:

```sh
JUJU_TEST_DATABASE=postgresql go test -v -run TestPostgreSQLSuite \
    ./domain/schema
```

Run some domain packages and group their failures:

```sh
JUJU_TEST_DATABASE=postgresql go test -json ./domain/blockdevice/... \
    ./domain/keymanager/... ./domain/changestream/... |
    go run ./scripts/pgknownfailures
echo "$?"
```

The first line ends with `0 failed for new causes`. The causes
`unquoted-user`, `sqlite-datetime` and `integer-for-boolean` are listed, and
the exit status is 0.

Kill a test process while it runs, then list its schemas:

```sh
go test -c -o /tmp/pruner.test ./internal/worker/changestreampruner
(cd internal/worker/changestreampruner &&
    JUJU_TEST_DATABASE=postgresql timeout -s KILL 5 \
        /tmp/pruner.test -test.count=50)
psql "$JUJU_TEST_POSTGRESQL_URL" -Atc \
    "SELECT nspname FROM pg_namespace WHERE nspname LIKE 'juju-pgtest-%'"
```

Normally one schema is listed. If none is, the process was killed between two
tests; repeat the step. Run the package again and repeat the query. The tests
pass and no schema is listed:

```sh
JUJU_TEST_DATABASE=postgresql go test -count=1 \
    ./internal/worker/changestreampruner
psql "$JUJU_TEST_POSTGRESQL_URL" -Atc \
    "SELECT nspname FROM pg_namespace WHERE nspname LIKE 'juju-pgtest-%'"
rm /tmp/pruner.test
```

Confirm that the generated files are up to date. The last command prints
nothing:

```sh
go generate ./domain/schema
git status --short
```

## Documentation changes

`CONTRIBUTING.md` describes how to select a test database and check for new
PostgreSQL failures. `domain/schema/AGENTS.md` describes how to regenerate the
PostgreSQL schema and write an override. The CLI and API are unchanged.

## Links

**Related PRs:** juju/juju#23907, juju/juju#24054, canonical/sqlair#195

~Issue and Jira card: none.~
