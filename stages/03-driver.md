# Stage 03: PG driver, positional bindings, errors

On 4.2: `pg-poc-4.2/03-driver` at `bbb0828d91`, eight commits, with no design
change. It still replaces SQLair with the `jameinel/sqlair` fork until
canonical/sqlair#195 lands. The driver tests pass on PostgreSQL with `-race`.
The rest of this record describes the 4.1 stack.

Branch `pg-poc/03-driver`, on `pg-poc/02-schema-move`.

- Goal: run sqlair and raw `database/sql` queries against PostgreSQL with
  the same error semantics callers expect.
- Steps:
  1. Add `github.com/jackc/pgx/v5` and a wrapping driver (for example
     `internal/database/postgresql`).
  2. Pass SQLair's native `$N` placeholders and positional arguments to
     pgx. Raw `database/sql` calls use `$N` too. Do not rewrite `?`, which
     is also a PostgreSQL operator.
  3. Extend `internal/database/errors.go` / `drivererrors` with PG SQLSTATE
     mapping (23505, 23503, 23502, 23514; retryable 40001, 40P01, 08xxx).
  4. Verify retries through `RetryingTxnRunner.Retry` and
     `drivererrors.IsErrRetryable`, including COMMIT-time failures.
     No `txn/transaction.go` change was needed; do not add duplicate retry
     logic based on the original implementation outline.
  5. Set `default_transaction_isolation=serializable` in the connection
     config (D7). Do not reset the session role; see the Stage 1 findings
     on `login_hook`.
- Verification: positional binding and remaining empty-membership rewrite
  tests; opt-in integration tests against a real PG.
- Test env var: `JUJU_POSTGRESQL_TEST_URL` (N6).
- Status: locally restacked at `03=b956541b66`, with top
  `09=c86110d274`. SQLair is temporarily replaced by
  `github.com/jameinel/sqlair` at `ae3d19efe2c6`, the approved head of
  canonical/sqlair#195; switch to its canonical landed revision when
  available. Raw-placeholder commits from juju/juju#24051 and
  juju/juju#24052 precede the driver change. The SQLair checksum cleanup
  is on this stage; the fixture checkpoint is on Stage 6. At the pre-push
  check, the restack was local and the published top was `09=95cafa4e25`.
  Recovery tags
  `pg-poc-before-redistribution-20261205/00` through `/09` preserve the
  published tips. Final acceptance remains open; see
  [Stage 6 evidence](06-compatibility.md#native-sqlair-bindings-2026-12-05).
- X2: the empty-`IN` rewrite is a PoC workaround for empty collections.
  The 2026-11-14 decision assigns the [upstream fix](../upstream/sqlair-empty-in/status.md)
  to Juju callers, preserving each operation's contract, not to sqlair
  rendering. Keep the rewrite until the caller fixes land and are
  reconciled into the PoC, then remove it. A sqlair placeholder release
  alone is insufficient; placeholder syntax is a separate driver concern.
- Restart notes:
  - Code: `internal/database/postgresql` (`driver.go`, `rewrite.go`, tests),
    `internal/database/drivererrors/postgresql.go` and edits to
    `drivererrors/errors*.go` and `internal/database/errors.go`.
  - API: `postgresql.Open(url, opts...) (*sql.DB, error)` and
    `postgresql.NewConnector(url, opts...) (driver.Connector, error)`;
    option `WithSearchPath(schemas...)`. The driver is also registered
    with `database/sql` as `juju-postgresql`. `sqlair.NewDB(db)` works on
    the result.
  - Run the integration tests with
    `JUJU_POSTGRESQL_TEST_URL=$(cat ~/.config/juju-pg-poc/db-url) go test -race ./internal/database/postgresql/`.
    Without the variable the integration suite skips; the rewrite tests
    always run.
  - The `errors_linux.go` edits are two one-line changes mirroring
    `errors_other.go`.
  - Next: review current driver contracts and targeted tests, not a repeat
    of initial implementation. Read OPERATIONS.md for backend proof and
    revision-specific evidence requirements.
- Findings (for later stages):
  - SQLair binds `$N` in first-appearance order. Raw `$N` must also
    follow first-appearance order for SQLite and dqlite; PostgreSQL uses
    the numeric index. Raw `?` no longer binds on PostgreSQL. SQLair's
    parser rejects raw `$N` in statements it prepares. Queries with no
    arguments still allow DDL scripts with several statements (pgx uses
    the simple protocol).
  - `search_path` and `default_transaction_isolation` are sent as startup
    parameters. Schema names are double-quoted, so hyphenated names such as
    model UUIDs work. Isolation is forced to `serializable` and cannot be
    overridden by the URL.
  - Role: `current_user` is `charmed_juju_owner` and `session_user` is
    `relation-N` on pooled connections; pgx's `ResetSession` does not run
    `DISCARD ALL` or `RESET ROLE`, so no extra `SET ROLE` is needed.
  - Retry: the transaction runner's `StdTxn`/`Txn` do not retry
    themselves; retries come from `RetryingTxnRunner.Retry`, which uses
    `drivererrors.IsErrRetryable`. That now covers 40001, 40P01, class 08,
    57P0x and pgconn "safe to retry" errors, so no change to
    `txn/transaction.go` was needed. A SERIALIZABLE failure can surface at
    `COMMIT`, which is also covered. The "cannot start a transaction within
    a transaction" `ROLLBACK` workaround there is SQLite only and harmless.
  - Error mapping: PostgreSQL has one SQLSTATE (23505) for unique and
    primary key violations. Primary key is identified by a `_pkey`
    constraint name suffix, which holds for default-named keys; Stage 4
    must not give primary keys custom names. Trigger errors map from
    `P0001` (plain `RAISE EXCEPTION`), so Stage 4's trigger translation
    (D12) should use the default errcode. `ErrConstraintRowID` has no PG
    equivalent and `database.IsErrConstraintRowID` is unchanged, and
    `database.IsExtendedErrorCode` (generic SQLite error) is not extended.
  - `drivererrors.IsError` / `IsErrorTarget` now include `*pgconn.PgError`,
    so `domain` error masking hides PG errors like SQLite ones.
  - `go mod tidy` added `pgx/v5` v5.11.0 plus `pgpassfile`, `pgservicefile`
    and `puddle/v2`.
  - Statement caching: pgx stdlib defaults to cached prepared statements;
    Stage 6 should watch for "cached plan must not change result type"
    errors when DDL changes under a live pool.
