# Title

fix: avoid SQLite connections for follower apply

# Body

Apply follower transactions directly to the VFS database instead of opening a
SQLite connection for every commit. Opening a connection runs
`PRAGMA synchronous=OFF`, which loads and parses the schema even though the
follower uses the connection only to reach the VFS file. This work grows with
schema size and runs on the Raft loop.

For databases in the node's VFS, open a connection only for initialization or
checkpointing. Resolve SQLite URI filenames through the opened file and cache
aliases only for databases owned by that VFS. Remove aliases and matching
registry entries when the database is deleted. If a URI selects another
dqlite VFS, retain connection-backed apply instead of caching its database.
Check for blocking locks before opening a checkpoint connection, and recheck
them during the checkpoint. The leader continues to use its existing
connection.

Add deterministic coverage for connection counts and follower lifecycle
behavior, plus a native benchmark comparing connectionless apply with the
previous open/apply/close pattern.

In an exploratory three-voter Juju A/B/A comparison, each 60-second trial
ran 16 `juju status` readers and 16 `juju config` writers across four models,
with writers capped at one call per second each. Both agents used Juju
`ef513572b1cc`; the control used dqlite `15a911c` and the patched agent used
`b9570f5`. Both were statically linked against SQLite 3.47.0 and libuv 1.51.0.
Each controller container had a four-CPU, 8-GiB limit. The same models were
used for two trials per arm, and all final tokens converged.

| Arm | Mean reads/s | Mean writes/s | Read p95 range | Config p95 range |
|---|---:|---:|---:|---:|
| Control | 8.53 | 9.48 | 3.64-3.82 s | 3.38-3.69 s |
| Patched | 32.17 | 15.75 | 0.84-0.95 s | 0.95-1.00 s |
| Control restored | 9.75 | 8.89 | 3.67-3.68 s | 4.11-4.23 s |

Throughput counts completions in the measurement window; latency includes
drained calls. The patched writers approached their aggregate 16/s cap, so
the result does not establish maximum write capacity. Runs were sequential on
one shared host, with rolling restarts between arms; Raft leadership was not
recorded. Swap was nearly full, although sampled intervals showed no
swap-out. This is an exploratory CLI workload, not a failover test or an
isolated production capacity estimate.

A separate static dqlite microbenchmark with 500 tables measured 6.32-6.72 ms
per legacy open/apply/close versus about 0.005 ms per connectionless apply.
That measurement excludes checkpoints, Raft, and network costs.

Addresses #939.

## Functional QA

Install the build dependencies on a Debian-based system:

```sh
sudo apt-get install -y autoconf automake libtool pkg-config make \
  libuv1-dev libsqlite3-dev liblz4-dev
```

Build and run the follower apply benchmark with small and larger schemas:

```sh
git clone --branch follower-apply https://github.com/jameinel/dqlite.git \
  dqlite-follower-apply
cd dqlite-follower-apply
autoreconf -i
./configure
make -j4 follower-apply-benchmark
./follower-apply-benchmark 1 200
./follower-apply-benchmark 250 200
```

Both runs should complete successfully and report timings for the legacy and
connectionless paths. The 250-table run creates 1,000 schema objects; the
legacy path should become substantially slower as the schema grows, while
connectionless apply should remain much cheaper. Exact timings depend on the
machine and SQLite build.

This benchmark replays transactions through the VFS and excludes checkpoints,
Raft, and network costs. It does not measure end-to-end HA throughput.
