# Issue draft: canonical/dqlite

- Destination: https://github.com/canonical/dqlite/issues/new
- Action: open a new issue (to be filed by @jameinel after review)
- Status: filed as
  [canonical/dqlite#939](https://github.com/canonical/dqlite/issues/939)
  on 2026-12-18 with paragraphs unwrapped; this hard-wrapped copy is the
  source text.

---

**Title:** Follower apply opens a new SQLite connection and reparses the
whole schema for every committed transaction

## Summary

We see a significant performance degradation when going from single-node dqlite
to HA dqlite. While we would expect some decrease because of the coordination
overhead, the actual decrease that we see is much higher than expected. We
believe the issue is that followers are reparsing the full schema when
applying new commits.

For every committed transaction it did not originate, a node opens a new
SQLite connection in `apply_frames`, uses it only to reach the VFS file
object, and closes it. dqlite's auto-extension open hook runs
`PRAGMA synchronous=OFF` on that connection. SQLite must load the schema
before running that pragma, so each follower apply parses every
`CREATE` statement in `sqlite_schema`. The cost grows with schema size:
about 2.8 ms per transaction for a 2,000-object schema, versus under
1 µs when the connection stays open. The leader reuses its own
connection, so a single-node cluster never pays this cost.

Followers apply newly committed entries on the Raft loop thread before
they acknowledge the entries they just stored. A database's write slot
on the leader is held until its commit is applied. Follower apply time
is therefore on the critical path of every write in a multi-node
cluster. We believe this is a major contributor to the disproportionate
HA cost described below, but we have not yet measured its exact share.

## Impact observed in Juju 4.1

Juju 4.1.0 bundles dqlite v1.18.8 and SQLite 3.47.0, statically linked
with musl. The behavior below is unchanged on `main` at
[`15a911c`](https://github.com/canonical/dqlite/commit/15a911c0c43cff9cf6c915d292243e08c3eeef95).

**Config writes on 16 models.** Concurrent clients ran `juju config`
against 16 models, each with its own database. The table shows CLI
writes/s, the mean of five phases. For comparison, it includes an
experimental Juju 4.1 PostgreSQL backend: first with three controllers
on one PostgreSQL server, then with a primary, a synchronous standby
and a streaming replica.

| Clients | dqlite, 1 node | dqlite, 3 nodes | PostgreSQL, 1 controller | PostgreSQL, 3 controllers | PostgreSQL, 3 controllers, replicated |
|---:|---:|---:|---:|---:|---:|
| 1 | 12.00 | 8.16 | 17.14 | 14.84 | 14.30 |
| 2 | 20.83 | 11.39 | 33.55 | 29.34 | 27.51 |
| 4 | 36.61 | 13.86 | 57.92 | 50.47 | 47.80 |
| 8 | 49.10 | 9.75 | 83.09 | 69.80 | 60.90 |
| 16 | 52.22 | 5.35 | 86.68 | 79.74 | 71.84 |

At 16 clients, three dqlite nodes deliver 90% less than one, and
throughput falls as clients increase beyond four. Write p95 is
6,387 ms, versus 526 ms on one node. The full PostgreSQL HA topology
costs 17%: 8% from more controllers and 10% from replication. The
writes are spread across 16 databases, so they do not all compete for
one database's write slot. Work that all databases on a node share,
such as follower apply on the Raft loop thread, fits this pattern.

**Charm hook execution.** A second test drove charm hooks through
two-unit relation rings spread across four model databases. Each hook
commits about seven small write transactions to its model database.
Cells are completed hops/s and p95 hop latency in ms:

| Active rings | dqlite, 1 | dqlite, 3 | MongoDB (Juju 3.6), 1 | MongoDB (Juju 3.6), 3 |
|---:|---:|---:|---:|---:|
| 1 | 2.60 · 444 | 2.33 · 527 | 3.77 · 279 | 3.25 · 351 |
| 8 | 21.72 · 422 | 9.66 · 1,236 | 29.38 · 293 | 23.03 · 452 |
| 16 | 41.22 · 522 | 9.77 · 5,046 | 59.32 · 291 | 47.62 · 409 |
| 24 | 50.87 · 674 | not reached | 86.57 · 302 | 66.83 · 497 |

A single dqlite node scales to about 50 hops/s. Three nodes plateau
near 10 hops/s and fail to seed 20 rings. On the same workload, Juju 3.6
with MongoDB loses about 20–25% going to three nodes.

All runs were on one host, one backend at a time, as exploratory
measurements rather than isolated engine comparisons.

A separate profiled three-node run used a config-write workload on four
models. Its busiest thread used 17–18% of a CPU on the leader and
67–83% on the two followers. SQLite parser and tokenizer leaf functions
(`yy_find_shift_action`, `yy_reduce`, `sqlite3GetToken`) took 4.15 of
26.30 and 5.61 of 30.00 sampled CPU seconds on the two followers.
Memory copying and allocation were also prominent. Client SQL runs only
on the dqlite leader, so the followers had no queries to parse. More
than half of all transaction attempts failed and were retried, and
commit p50 was 48–49 ms. The native samples had no caller stacks, and
one-node runs were not profiled the same way. The profile is consistent
with the mechanism below but does not prove it.

## Where the cost comes from

Code links below point to `main` at `15a911c`.

1. [`apply_frames`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/fsm.c#L56-L66)
   reuses `db->active_leader->conn` on the node that originated the
   transaction. Otherwise it calls `db__open()` (`sqlite3_open_v2`).
   It [closes that connection](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/fsm.c#L87-L90)
   after every apply.
2. [`VfsApply`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/vfs.c#L2907-L2977)
   uses the connection to get the `vfsMainFile` via
   `SQLITE_FCNTL_FILE_POINTER`. From there it works on `f->database`
   directly: it takes the WAL write lock in `shm`, calls
   `vfsWalAppend`, invalidates the WAL-index header and unlocks. Only
   [`vfsCheckpoint`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/vfs.c#L3010-L3042)
   needs a real connection, and only once `wal.n_frames` reaches
   `checkpoint_threshold`.
3. [`vfsOpenHook`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/vfs.c#L2551),
   registered with `sqlite3_auto_extension`, runs
   [`PRAGMA synchronous=OFF`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/vfs.c#L2566)
   on every new connection.
4. In SQLite, `synchronous` is flagged
   [`NeedSchema`](https://github.com/sqlite/sqlite/blob/version-3.47.0/tool/mkpragmatab.tcl#L225-L226).
   `sqlite3Pragma` therefore
   [calls `sqlite3ReadSchema`](https://github.com/sqlite/sqlite/blob/version-3.47.0/src/pragma.c#L505-L508),
   and [`sqlite3InitOne`](https://github.com/sqlite/sqlite/blob/version-3.47.0/src/prepare.c#L198)
   parses every `CREATE` statement in the schema. On a connection that
   stays open, later transactions only compare the 4-byte schema cookie.
5. The pragma has no effect on this connection. Every dqlite file's
   `xSync` is
   [`vfsNoopSync`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/vfs.c#L909),
   and the follower connection runs no SQL.

## Why it matters more with followers

- In [`appendFollowerCb`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/raft/replication.c#L935-L1026),
  a follower persists the new entries and advances `commit_index` from
  `leader_commit`. It then
  [runs `replicationApply`](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/raft/replication.c#L1002-L1009)
  synchronously before
  [sending the result](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/raft/replication.c#L1026).
  Applying earlier commits therefore delays the acknowledgment of the
  entries just stored.
- All databases on a node share one Raft log and one loop thread. Apply
  work for one database delays acknowledgments for writes to every
  other database.
- On the leader, a database's single-writer slot (`active_leader`) is
  [taken at the first write statement](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/leader.c#L470-L473)
  and
  [released only after the commit is applied](https://github.com/canonical/dqlite/blob/15a911c0c43cff9cf6c915d292243e08c3eeef95/src/leader.c#L580-L587).
  Other writers to that database wait, or get `SQLITE_BUSY` after their
  busy timeout. Extra follower latency therefore lowers the write
  ceiling of each database, not just per-request latency. Retries
  caused by contention then add more load.

A single node also has one writer per database. Its slot is held only
for local execution and the local disk write, with no per-commit schema
parse. With followers, each commit's quorum path includes a follower
apply that parses the full schema and competes with every other
database's applies on the same thread.

## History

- Until the 2020 VFS v2 rewrite, followers kept a persistent
  replication connection (`db->follower`).
- From v1.9 to v1.18.0, `VfsApply` found the database by name without a
  connection. However, `maybeCheckpoint` opened a follower connection
  (which ran `PRAGMA synchronous=OFF`) and closed it again after every
  apply on every node. It opened the connection
  [before checking the threshold](https://github.com/canonical/dqlite/blob/v1.18.0/src/fsm.c#L109-L133)
  ([`ecf9b8d`](https://github.com/canonical/dqlite/commit/ecf9b8d);
  checked at v1.9.0, v1.11.0, v1.14.0 and v1.18.0).
- #783 (first released in v1.18.2) passed a connection to `VfsApply` to
  avoid looking up the database by name. The leader now reuses its
  connection, but followers open one per apply. This removed the cost
  from single-node clusters and left it on followers, which widened the
  HA gap.

## Reproduction without Juju

The script below builds schemas with N tables, each with two indexes and
one trigger. For each schema it times dqlite's follower pattern (open,
`PRAGMA synchronous=OFF`, close) against the same pragma on a connection
that stays open.

<details>
<summary><code>synthetic_parse.py</code></summary>

```python
import os, sqlite3, sys, tempfile, time

ITERATIONS = 200

def build(path, n):
    c = sqlite3.connect(path)
    c.execute("PRAGMA journal_mode=WAL")
    for i in range(n):
        c.execute(f"CREATE TABLE t{i} (id INTEGER PRIMARY KEY, uuid TEXT "
                  f"NOT NULL, name TEXT, life_id INT NOT NULL DEFAULT 0, "
                  f"data BLOB)")
        c.execute(f"CREATE UNIQUE INDEX t{i}_uuid ON t{i}(uuid)")
        c.execute(f"CREATE INDEX t{i}_name ON t{i}(name, life_id)")
        c.execute(f"CREATE TRIGGER t{i}_upd AFTER UPDATE ON t{i} WHEN "
                  f"NEW.name != OLD.name BEGIN UPDATE t{i} SET life_id = "
                  f"life_id + 1 WHERE id = NEW.id; END")
    c.commit()
    c.close()

def per_op_ms(fn):
    start = time.perf_counter()
    for _ in range(ITERATIONS):
        fn()
    return (time.perf_counter() - start) * 1000 / ITERATIONS

with tempfile.TemporaryDirectory() as tmp:
    print("tables objects fresh_ms reuse_ms")
    for n in [int(a) for a in sys.argv[1:]] or [1, 50, 250, 500]:
        path = os.path.join(tmp, f"s{n}.db")
        build(path, n)
        def fresh():
            c = sqlite3.connect(path)
            c.execute("PRAGMA synchronous=OFF")
            c.close()
        keep = sqlite3.connect(path)
        keep.execute("PRAGMA synchronous=OFF")
        print(n, n * 4, round(per_op_ms(fresh), 3),
              round(per_op_ms(lambda: keep.execute(
                  "PRAGMA synchronous=OFF")), 4))
        keep.close()
```

</details>

Results with SQLite 3.46.1 on x86-64 Linux with glibc (mean of 200):

| Tables | Schema objects | Open + pragma + close (ms) | Pragma on open connection (ms) |
|---:|---:|---:|---:|
| 1 | 4 | 0.064 | 0.0007 |
| 50 | 200 | 0.293 | 0.0007 |
| 250 | 1,000 | 1.337 | 0.0007 |
| 500 | 2,000 | 2.752 | 0.0007 |

Juju's real schemas measure the same way. The controller database (97
tables, 184 indexes, 89 triggers, 20 views) takes about 1.0 ms. A model
database (252 tables, 440 indexes, 292 triggers, 60 views) takes about
2.9 ms. Opening and closing without the pragma takes about 0.015 ms. A
parsed model schema uses about 0.96 MB of schema heap per connection.
Juju links SQLite statically with musl, whose allocator is usually
slower than glibc's, so the cost there is probably higher. We have not
measured it.

## Possible fixes

1. **Connectionless follower apply (our preference).** When no local
   connection originated the transaction, find the `vfsDatabase`
   directly. Look it up by name, as before #783, or cache it in
   `struct db` and invalidate it on delete. Then do the same
   lock/append/invalidate/unlock steps `VfsApply` already does on
   `f->database`. Open a short-lived connection only to create a
   database on its first apply, or to checkpoint once the threshold is
   reached. This removes the per-commit open and parse and holds no
   extra memory.
2. **Persistent follower connection per database.** This is simple, but
   each node keeps one more parsed schema per database: about 1 MB per
   model database in Juju, which can have hundreds. It also needs care
   around snapshot restore, `delete_database` and checkpoint locking.
3. **Stop the open hook from loading the schema.** `xSync` is already a
   no-op and the VFS reports `SQLITE_IOCAP_POWERSAFE_OVERWRITE`, so WAL
   frames are not padded. Dropping or deferring
   `PRAGMA synchronous=OFF` may therefore be safe and would make every
   short-lived connection cheap, including snapshot, restore and
   checkpoint connections. It changes the setup of every connection,
   though, and needs a careful review of what the synchronous level
   still affects.

Separately, acknowledging appended entries before applying committed
ones would keep any apply cost off the commit path. That is a larger
Raft change and is not needed to fix this issue.

We are happy to open a PR for option 1, or another approach you prefer.
We can also run the Juju A/B with it.

## Catching this class of regression

The `dqlite-benchmark` command in go-dqlite can already run a
three-node cluster. Its `kvwrite` workload uses a one-table schema,
where open + pragma costs about 0.06 ms, so this effect does not show
up. Two cheap additions would catch it without Juju:

- **A deterministic test in dqlite.** Apply many transactions on a
  follower and assert that no SQLite connection is opened, or the
  schema is not loaded, except to create the database or run a
  threshold checkpoint. This does not depend on timing or hardware.
- **A schema-size option for `dqlite-benchmark`.** For example,
  `--schema-tables N` would create N padding tables with indexes and
  triggers before the workload. Tracking the three-node to one-node
  throughput ratio would flag this kind of regression. It could run as
  a non-gating job, triggered by a comment like the existing
  "please test downstream" workflow.

We can contribute the benchmark option.

## Questions

- Does a follower apply need a full connection for anything besides
  reaching the `vfsMainFile` and checkpointing?
- Does multithreaded execution (#747) add constraints on touching
  `vfsDatabase` and `shm` without a connection, as `VfsApply` did
  before #783? `VfsApply` already takes `shm` locks directly through
  `f->database`, so we expect not.
