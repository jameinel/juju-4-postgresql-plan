# Checkpoint lock can prevent rollback and leave a write transaction open

## Summary

If the checkpoint lock is held, the gateway rejects `ROLLBACK` with
`SQLITE_BUSY: checkpoint in progress` before executing it. The SQLite write
transaction remains open. After the lock is released, another `BEGIN` on
the same connection fails with `cannot start a transaction within a
transaction`; retrying `ROLLBACK` clears the state.

This matters to clients that consider a transaction finished after a failed
rollback and return the connection to a pool. For example, with go-dqlite
v3.0.4 and Go's `database/sql`, we observed the connection being reused with
the write transaction still active. A subsequent pool user could see its
uncommitted changes. Reuse depends on pool configuration and timing.

## Reproduction: current behavior

The following unit test uses the existing gateway fixture and forces the
checkpoint lock to be held; it does not depend on the timing of a real
checkpoint. Add it to `test/unit/test_gateway.c` after the `exec` fixture
and its `simple` test:

```c
TEST_CASE(exec, rollback_while_checkpoint_locked, NULL)
{
	struct exec_fixture *f = data;
	sqlite3 *other;
	sqlite3_file *file;
	sqlite3_stmt *stmt;
	(void)params;

	EXEC_SQL("CREATE TABLE test(n INT)");
	EXEC_SQL("BEGIN");
	EXEC_SQL("INSERT INTO test VALUES(42)");

	/* Simulate a checkpoint holding the VFS checkpoint lock. */
	int flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE;
	int rv = sqlite3_open_v2("test", &other, flags,
				 f->servers[0].config.vfs.name);
	munit_assert_int(rv, ==, SQLITE_OK);
	rv =
	    sqlite3_file_control(other, NULL, SQLITE_FCNTL_FILE_POINTER, &file);
	munit_assert_int(rv, ==, SQLITE_OK);
	rv = file->pMethods->xShmLock(file, 1, 1,
				      SQLITE_SHM_LOCK | SQLITE_SHM_EXCLUSIVE);
	munit_assert_int(rv, ==, SQLITE_OK);

	/* The gateway rejects ROLLBACK and leaves the write transaction open. */
	EXEC_SQL_SUBMIT("ROLLBACK");
	ASSERT_CALLBACK(SQLITE_BUSY, FAILURE);
	ASSERT_FAILURE(SQLITE_BUSY, "checkpoint in progress");
	munit_assert_int(sqlite3_txn_state(f->gateway->leader->conn, NULL), ==,
			 SQLITE_TXN_WRITE);

	rv = file->pMethods->xShmLock(file, 1, 1,
				      SQLITE_SHM_UNLOCK | SQLITE_SHM_EXCLUSIVE);
	munit_assert_int(rv, ==, SQLITE_OK);
	munit_assert_int(sqlite3_close(other), ==, SQLITE_OK);

	/* Releasing the lock does not itself roll back the transaction. */
	EXEC_SQL_SUBMIT("BEGIN");
	WAIT;
	ASSERT_CALLBACK(SQLITE_ERROR, FAILURE);
	ASSERT_FAILURE(SQLITE_ERROR,
		       "cannot start a transaction within a transaction");
	EXEC_SQL("ROLLBACK");
	munit_assert_int(sqlite3_txn_state(f->gateway->leader->conn, NULL), ==,
			 SQLITE_TXN_NONE);
	EXEC_SQL("INSERT INTO test VALUES(43)");

	/* The original insert was rolled back; the new insert succeeded. */
	rv = sqlite3_prepare_v2(f->gateway->leader->conn,
				"SELECT sum(n) FROM test", -1, &stmt, NULL);
	munit_assert_int(rv, ==, SQLITE_OK);
	munit_assert_int(sqlite3_step(stmt), ==, SQLITE_ROW);
	munit_assert_int(sqlite3_column_int(stmt, 0), ==, 43);
	munit_assert_int(sqlite3_finalize(stmt), ==, SQLITE_OK);
	return MUNIT_OK;
}
```

With the project's build dependencies installed, build and run the test:

```sh
autoreconf -i
./configure --enable-debug
make -j2 unit-test
./unit-test gateway/exec/rollback_while_checkpoint_locked
```

The test passes by asserting the current behavior: the first rollback is
rejected, the transaction remains open, a new `BEGIN` fails, and retrying
the rollback restores normal operation.

## Example regression test: rollback completes

The following test expresses one possible desired behavior: a rollback
submitted during the lock eventually succeeds, including if it must wait
until the lock is released. It then verifies that no transaction remains,
another transaction can begin, and the original insert was rolled back.
Add it beside the test above and run it using:

```sh
make -j2 unit-test
./unit-test gateway/exec/rollback_completes_after_checkpoint_lock
```

```c
TEST_CASE(exec, rollback_completes_after_checkpoint_lock, NULL)
{
	struct exec_fixture *f = data;
	sqlite3 *other;
	sqlite3_file *file;
	sqlite3_stmt *stmt;
	(void)params;

	EXEC_SQL("CREATE TABLE test(n INT)");
	EXEC_SQL("BEGIN");
	EXEC_SQL("INSERT INTO test VALUES(42)");

	/* Simulate a checkpoint holding the VFS checkpoint lock. */
	int flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE;
	int rv = sqlite3_open_v2("test", &other, flags,
				 f->servers[0].config.vfs.name);
	munit_assert_int(rv, ==, SQLITE_OK);
	rv =
	    sqlite3_file_control(other, NULL, SQLITE_FCNTL_FILE_POINTER, &file);
	munit_assert_int(rv, ==, SQLITE_OK);
	rv = file->pMethods->xShmLock(file, 1, 1,
				      SQLITE_SHM_LOCK | SQLITE_SHM_EXCLUSIVE);
	munit_assert_int(rv, ==, SQLITE_OK);

	/* Allow the rollback either to complete immediately or wait for unlock. */
	EXEC_SQL_SUBMIT("ROLLBACK");
	rv = file->pMethods->xShmLock(file, 1, 1,
				      SQLITE_SHM_UNLOCK | SQLITE_SHM_EXCLUSIVE);
	munit_assert_int(rv, ==, SQLITE_OK);
	munit_assert_int(sqlite3_close(other), ==, SQLITE_OK);
	if (!f->context->invoked) {
		WAIT;
	}
	ASSERT_CALLBACK(0, RESULT);
	munit_assert_int(sqlite3_txn_state(f->gateway->leader->conn, NULL), ==,
			 SQLITE_TXN_NONE);
	EXEC_SQL("BEGIN");
	EXEC_SQL("ROLLBACK");

	/* The original insert must not remain visible. */
	rv = sqlite3_prepare_v2(f->gateway->leader->conn,
				"SELECT count(*) FROM test", -1, &stmt, NULL);
	munit_assert_int(rv, ==, SQLITE_OK);
	munit_assert_int(sqlite3_step(stmt), ==, SQLITE_ROW);
	munit_assert_int(sqlite3_column_int(stmt, 0), ==, 0);
	munit_assert_int(sqlite3_finalize(stmt), ==, SQLITE_OK);
	return MUNIT_OK;
}
```

On commit `15a911c`, this test fails at `ASSERT_CALLBACK(0, RESULT)`:

```text
assertion failed: f->context->status == 0 (5 == 0)
```

The status is `SQLITE_BUSY` (5). This test proposes successful rollback, not
the only possible solution: alternatively, a client that receives an error
could ensure that the connection is not reused with the transaction open.

For applications that treat the failed rollback as final, the connection
must not be reused with the previous transaction still open. The
appropriate fix may involve the gateway, affected client drivers, or both.

## Environment and context

The C test passed on dqlite commit `15a911c` with SQLite 3.46.1. A separate
end-to-end Go reproduction showed connection reuse with the installed
dqlite 1.18.8 library, go-dqlite v3.0.4, and Go 1.27.5.

This was investigated after checkpoint warnings and a SIGSEGV in a Juju
workload. The crash has not been reproduced or explained, and there is no
evidence that this rollback behavior caused it. These tests do not establish
that Juju reused the affected connection.
