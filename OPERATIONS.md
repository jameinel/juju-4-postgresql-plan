# Build and validation reference

Read the relevant section when building, testing, regenerating schemas or
operating the PoC. PLAN.md keeps the always-needed safety and stack rules.
Follow the code repository's AGENTS.md and nested guidance as well.

The build, bootstrap and dqlite instructions describe the current 4.1-based
stack. [Differences on `main`](#differences-on-main-42) lists what changes
with the 4.2 rebase; update this file as each one is ported and verified.

This reference operates the PostgreSQL PoC, not stock upstream. Upstream
SQL/schema breakouts use
[their own acceptance contract](UPSTREAM-PLAN.md#purpose-and-sqlschema-acceptance)
and [validation guide](.github/skills/upstream-breakout/references/validation.md):
SQL/schema-level correctness reasoning plus SQLite and real-dqlite checks.
They do not require this PoC harness or a PostgreSQL run. A PoC PostgreSQL
pass does not establish that a shared schema defect has been corrected.

## Exceptional stack operations

Routine new-stage/fix/restack/push commands stay in PLAN.md. For an
approved amendment, create `git commit --fixup=<sha>` from the top, then
run `GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash --update-refs <base>`.
Use the current base from PLAN.md, not a historical hash.

For a new upstream base, only when the user asks:
`git rebase --update-refs --onto <new-base> <old-base> <top>`, then update
PLAN.md. Inspect the graph and verify adjacent branch ancestry after any
restack. Stop on conflicts or unexpected duplicated/skipped commits;
[earlier recovery history](history/compatibility.md#historical-runs-and-restacking)
is diagnostic context, not a command to repeat blindly.

## Local tools

- `juju` on PATH is Juju 3.6. Use it only for the PostgreSQL hosting
  controller. Use the explicit built client path for PoC controllers.
- `juju_4` is a reference snap, not proof that the modified tree still
  works with dqlite. Benchmark baselines must identify an exact revision.
- Build from the intended worktree with `export GOBIN="$(mktemp -d)"`
  followed by `make go-install`. Put that directory first on `PATH` and
  invoke `"$GOBIN/juju"` for bootstrap without `--build-agent`; it packages
  the adjacent, matching agent and hook tools. `--build-agent` instead
  rebuilds in the current Go module, which can select the wrong checkout.
  Verify the running backend and uploaded agent hash before workloads.
  `make install` includes schema regeneration; `make go-install` does not.
- Agent sessions see `~/.local/bin`, not `~/go/bin`, on PATH. The lint
  tools (`golangci-lint`, `gci`, `govulncheck`, `go-licenses`) were installed
  in `~/.local/bin`; `shellcheck` is in `/usr/bin`. Use the Go snap's
  `gofmt`, not an older system copy. Check versions when recording results.
- Run the repository-prescribed gci command on touched, non-generated Go
  files. Run `make pre-check`; report whether `STATIC_ANALYSIS=1` was
  enabled rather than treating the default target as full static analysis.
- Read third-party source from local clones under
  `~/dev/go/src/github.com/<owner>/<repo>` rather than the GitHub API.
  Existing clones: `canonical/postgresql-operator` (16 charm on `16/edge`),
  `canonical/postgresql-single-kernel-library`, `canonical/data-integrator`.
  Go module sources are in the module cache.

### Differences on `main` (4.2)

Read from `main` at `a6056f4a69`. The dqlite test run and the snap build and
bootstrap below have been done on this host.

- **dqlite tests** link the host's `libdqlite` instead of a bundled static
  build. There is no `scripts/dqlite`, `_deps` or `musl-gcc`. The
  `make run-go-tests` command below is unchanged, and its lease example
  passed with `-race` against host libdqlite 1.18.8.
- **`make install-dqlite-dependencies`** uses `sudo` and `ppa:dqlite/dev`, and
  requires the PPA version to equal the controller snap's dqlite pin. Ask
  before running it.
- **The controller is a separate binary and snap.** `cmd/jujud` runs the
  controller and database workers; `cmd/jujuagentd` is only the machine
  agent. `make jujud-snap-build` builds the snap with `snapcraft` and LXD,
  both installed here. Later runs patch only the `jujud` binary into the
  existing snap, so run `make jujud-snap-clean` first when the bundled
  libraries change.
- **Bootstrap** of a locally built controller needs that snap: use
  `--build-snap`, or build it first and pass `--controller-snap-path`. The
  snap's version must equal the client's. Building the client and agent
  alone, as described above, does not deliver a modified controller. The
  [Stage 9 steps](stages/09-bootstrap.md#bootstrap-steps) are known to work.
- **`juju_db_repl` is gone.** Use `jujud.db-repl` on the controller machine.
  On a PostgreSQL controller it prints its banner and then hangs; query the
  server with `psql` instead.
- **Controller startup settings** come from `runtime.conf`
  (`internal/controllerruntimeconfig`), not `agent.conf`. From
  `pg-poc-4.2/07-config` on, that includes the PoC's backend settings.

### Real dqlite test runs

An untagged `go test` uses the SQLite fallback; it does not exercise the
real dqlite driver. Use `make run-go-tests` from the target checkout for
real dqlite. The target adds `dqlite,libsqlite3`, selects the bundled
`musl-gcc`, and supplies the CGO include paths, static libraries and linker
flags. It does not depend on dqlite being registered with system
`pkg-config` or `musl-gcc` being on the original `PATH`.

The paths come from that checkout's `scripts/dqlite/Makefile`. In this
Linux/amd64 PoC tree they are `_deps/dqlite-deps-4.0-amd64` (including
`include/dqlite.h` and the archives) and
`_deps/musl-amd64/output/bin/musl-gcc`. Other architectures and branches
may select different paths. Inspect the selected paths before running:
the Makefile's `*-install-if-missing` prerequisites may provision missing
dependencies. Reuse an existing `_deps` rather than downloading another
copy; upstream worktrees may share it as described in UPSTREAM-PLAN.md.

For example, substituting the affected package and test selection:

```bash
set -o pipefail
unset JUJU_POSTGRESQL_TEST_URL
timeout 150s make run-go-tests TEST_PACKAGES=./domain/lease/state \
  TEST_ARGS='-v -race -count=1 -timeout 120s' \
  TEST_FILTER='TestStateSuite/TestClaimLeaseSuccessAndLeaseQueries' \
  2>&1 | tee "$LOG_FILE"
```

For a package suite omit `TEST_FILTER`. Use a log outside both
repositories, and apply the bounded-run and progress rules below.
`make go-test-alias` prints the equivalent environment when a direct
`go test` invocation is needed.

### Snap Go output redirection

`go` is the snap (`/snap/bin/go`). A plain file redirection such as
`go test ./pkg > "$LOG" 2>&1` leaves the log empty, and the exit code
still reports the result. AppArmor's `snap-confine` profile denies
inheriting a writable file descriptor (`apparmor="DENIED"
operation="file_inherit" profile="/usr/lib/snapd/snap-confine"` in
`journalctl -k`), and the kernel replaces the descriptor with a null
file. This affects every path (`/tmp`, `$HOME`, `/dev/shm`). Pipes are
permitted, so always pipe:

```bash
set -o pipefail
go test ... 2>&1 | tee "$LOG_FILE"
```

The same applies to `go` run by `make` or a script, because it inherits
their file descriptors: pipe `make` output too. At the first check-in,
confirm that the log is growing.

## Bounded runs and check-ins

Use normal tool parallelism defaults, adjusting for current host load.
For PoC PostgreSQL runs, also respect the shared test-server budget in
[PostgreSQL test runs](#postgresql-test-runs). That server budget does not
apply to SQLite/dqlite runs.

Nothing an agent starts may run for more than about two minutes without a
progress check (N13). The go test timeout ends a hang; it is not how a
hang should be noticed.

- Tests follow the code repository's AGENTS.md: they block on an event
  that must happen, with no explicit timeout branch. A test's only bound
  is the binary's `-timeout`, which panics with every goroutine's stack.
  Use `-timeout 120s` per run, inside an outer `timeout` about 30 s
  longer.
- For targeted validation, split work so each run fits that budget: one
  package per run, and for a slow PostgreSQL package one suite or a group
  of its tests per run, for
  example `-run '^TestStateSuite$/^Test(Get|Set)'`. `tc` runs each suite
  method as a subtest. At about 2.5 s per `ModelSuite` test on
  PostgreSQL, one run holds about 40 tests. `go test -list .` lists only
  the suites; count methods in the source.
- A run that cannot be split, such as stress, a benchmark or a parallel
  multi-package sweep ([PostgreSQL test runs](#postgresql-test-runs)),
  gets an agreed budget. Run it in the background and check it at least
  every two
  minutes, reporting tests finished, the current test and failures so
  far.
- Always pass `-v` and `tee` the output to a uniquely named log, for
  example `/tmp/<pkg>-<backend>-$$.log`. Without `-v`, `go test` holds a
  package's output until the package finishes, so the log shows no
  progress.
- At each check, compare the log's latest `=== RUN` and `--- PASS/FAIL`
  lines with the previous check. A test running far beyond its usual few
  seconds is a suspected stall. Collect evidence before stopping it:
  - `pg_stat_activity` for this database: sessions waiting on a lock
    (`wait_event_type = 'Lock'`), long statements, or sessions idle in a
    transaction.
  - A goroutine dump: `kill -QUIT <pid>` on the test binary itself (the
    `<pkg>.test` child of `go test`, or a binary built with `go test -c`)
    prints every goroutine's stack and exits.

  Then record the run as inconclusive.
- PostgreSQL test sessions fail a lock wait after 30 s, a statement after
  60 s and an idle transaction after 60 s (N14), so a database-side block
  surfaces as a test error.
- Known blocking pattern: `workertest.CleanKill` / `DirtyKill` deferred in
  a test waits on `c.Context()`, which `testing` cancels only after the
  test function returns. If the worker goroutine has already ended, for
  example because a gomock expectation failed inside it, the kill blocks
  until `-timeout`. Look in the log for the gomock failure
  ("Unexpected call", "missing call(s)") above the timeout panic.

## PostgreSQL test runs

`JUJU_POSTGRESQL_TEST_URL` opts the harness into PostgreSQL (N6). Without
it, tests use the existing SQLite/dqlite path. With it, every suite built
on `DqliteSuite` is redirected, not just previously verified suites.
Select packages by N16's tiers and levels (smoke, full, readiness).

- Run multiple PostgreSQL packages, such as `./domain/...`, in parallel
  from one `go test` invocation with `-p 4` to `-p 8`. Use a server
  deployed with the `unit-test` profile (N17). Tests within a package run
  serially, so parallelism comes only from running packages at the same
  time. A small `-p` cuts wall time substantially. A higher `-p` stops
  helping once the run is limited by its slowest package,
  `domain/application/state` (500–560 s). For a sweep of about 138
  packages, `-p 8` took about 10 minutes, compared with about 58 minutes
  when packages ran one at a time
  ([measurements](stages/06-compatibility.md#06-test-speed-result)).
  Concurrent invocations may share the server while their `-p` values
  sum to at most 8 (N19); bootstrap, benchmarks, PostgreSQL stress runs
  and full sweeps need the server to themselves. The harness takes a
  per-process schema change lock
  key (N17, from `08=eac5b916c7`), so packages no longer queue on D53.
  Below that revision, or on a server with 64 locks per transaction, run
  one package at a time: parallel packages queue on D53 or exhaust the
  lock table (SQLSTATE 53200).
- Prove backend selection after harness/environment changes: run the
  selected suite with
  `postgres://nobody@127.0.0.1:1/none?connect_timeout=2` and require a
  connection failure. A previous Stage 6 run silently used SQLite.
- Use `-count=1`. Use `-race` for mutex/goroutine code and bounded stress
  for goroutine, tomb or catacomb code, as required by AGENTS.md.
- Bound every run as in [Bounded runs](#bounded-runs-and-check-ins).
  The application and removal-model packages have taken 16–17 minutes on
  PostgreSQL. When validating a targeted change in them, run only the
  affected suites or test groups. Give a sweep a timeout that covers
  these packages. A timeout is not evidence of a functional regression.
  The cost is per-test setup, not query speed (see below).
- Do not print the database URL. Obtain it from the private file or the
  environment. Capture `go` output with a pipe, not a file redirection
  (see [Snap Go output redirection](#snap-go-output-redirection)).

Example for one small package; substitute the task's package and budgets:

```bash
set -o pipefail
export JUJU_POSTGRESQL_TEST_URL="$(cat ~/.config/juju-pg-poc/db-url)"
timeout 150s go test -count=1 -race -timeout 120s -v ./internal/database/postgresql/ \
  2>&1 | tee "$LOG_FILE"
```

Example for a parallel sweep of the domain packages:

```bash
set -o pipefail
export JUJU_POSTGRESQL_TEST_URL="$(cat ~/.config/juju-pg-poc/db-url)"
timeout 50m go test -count=1 -p 4 -timeout 45m ./domain/... \
  2>&1 | tee "$LOG_FILE"
```

### Why PostgreSQL state tests are slow

Measured 2026-10-26 on the shared test server (PostgreSQL 16.15 in LXD
container `juju-089db6-0`, ZFS pool backed by a loop file on host ext4).
The removal-model package took 67 s on SQLite and 713–983 s on
PostgreSQL. The median test time went from 0.17 s to 2.1–2.8 s.

- Each `ModelSuite` test applies the full model DDL (156 patches) to a
  fresh schema in about 2.4 s, then `DROP SCHEMA ... CASCADE` takes about
  0.4–0.5 s. Each test writes about 12 MB of WAL. A write commit takes about
  2 ms and a read-only transaction about 0.5 ms, so the test bodies
  themselves are cheap.
- The DDL time is index builds. The model DDL creates 250 tables and 688
  btree indexes (438 primary key, unique and explicit indexes, plus 250
  TOAST indexes). PostgreSQL 16 `nbtsort.c` fsyncs every WAL-logged index
  build (`smgrimmedsync`), even for an empty table. On this storage that
  costs about 3.5 ms per index, or about 2.4 s per model.
- Synthetic evidence (500 objects in one statement):

  | Objects | Time |
  |---|---|
  | Views | 0.24 s |
  | Tables, no index | 0.24 s |
  | Tables with an integer primary key | 2.09 s |
  | Tables with a text primary key | 3.89 s |
  | Temporary tables with a text primary key (no WAL or fsync) | 0.68 s |

  `synchronous_commit=off` does not change the single-transaction time,
  because these fsyncs are not commit fsyncs.
- Run-to-run drift follows fsync latency on the loop-backed pool and host
  I/O load. The catalogs have no dead tuples, and catalog-only DDL is fast,
  so catalog bloat is not the cause.
- When comparing timings, alternate the variants (for example A B C C B
  A) and record `/usr/bin/time -v`, load, pressure stall information
  (`/proc/pressure`), `vmstat`, and checkpoint, WAL and catalog
  autovacuum deltas (`pg_stat_bgwriter`, `pg_stat_wal`,
  `pg_stat_sys_tables`). On 2026-10-28 one variant's runs differed by
  15% within minutes. The PoC role cannot run `CHECKPOINT` (it lacks
  `pg_checkpoint`) or vacuum the system catalogs (superuser only on
  PostgreSQL 16). Autovacuum already runs on the catalogs about 12 times
  during a 20 s package. `VACUUM FULL` of a catalog would block every
  session on the shared server.
- ZFS is not the main cause. A 500-file create+write+fsync loop costs
  0.87 ms per file in the container, 0.66 ms on host ext4. In a scratch
  cluster inside the container, 500 text-PK tables took 1.15 s on ZFS,
  0.33 s with `fsync=off` and 0.26 s on tmpfs.
- Server profiles (`deploy-postgresql.py --profile`, stage 01, renamed
  2026-11-05 by N17): `production` (charm defaults), `dev-controller`
  (default; trimmed logs and WAL, fsync on, no real speed-up; was
  `testing`) and `unit-test` (was `disposable`: `fsync=off`,
  `full_page_writes=off` and `max_locks_per_transaction=512`, set through
  Patroni because the charm cannot set them; a crash can corrupt the
  cluster). fsync off on the shared server, 2026-10-26: 500 text-PK tables
  3.9 s -> 0.6 s. The charm rejects
  `synchronous_commit=off` and pins it in the local Patroni file, so it can
  only be set per connection.
- Remaining options:
  - Use ZFS `sync=disabled` (needs root on the host).
  - Use PostgreSQL 17 or later, whose bulk-write API passes the index sync
    to the checkpointer.
  - Use storage that is not loop-backed.
  - Change the harness, for example to clone a template database or reuse a
    schema per suite. This changes test isolation and needs a decision.

`LOG_FILE` must name a file outside both repositories. Capture the pipeline
exit status immediately in automation. For the default-backend run, unset
`JUJU_POSTGRESQL_TEST_URL` explicitly. Record build tags: an untagged
SQLite test run does not prove the actual dqlite runtime works.

For stress, compile the target package with `-race` and run the selected
suite through a bounded `stress` invocation. Use one process for PG (for
example `stress -p 1`); terminate only the specific run and account for
leftover test schemas. Do not infer a stall solely from an interval with
no log output. Inspect progress and resources before stopping a run.

## Required evidence

### Incremental layers and final-stack coverage

Validate each layer's changed behavior and affected fixture/helper
consumers on both backends. After integration, run those affected checks
at the top; do not repeat unrelated full package suites at every restack.
Expand the selection for shared-code, schema, harness or semantic conflict
changes according to their impact. Compile affected packages during this
phase; reserve the full build and full agreed test selection for the
completed, restacked tip, once per backend. Required targeted repetitions,
watcher stress and explicit known failures/skips remain in force.

### Recording results

For each required run, record: source revision, package/suite selector,
backend and build tags, command/budget, exit status, failures and skips,
and a redacted log location. Keep three states distinct: passed at the
recorded revision, fixed but not rerun, and not run/failed.

A run interrupted by disk exhaustion or timeout is inconclusive. After a
restack, earlier passes are historical evidence, not passes of the new
revision. A skip must have an approved backend-specific reason (N10), not
merely an outstanding portability failure. Retain typed error assertions
where exposed; where state-layer masking hides driver errors, assert the
intended domain error or specific message, not just any failure.

Current Stage 6 results and remaining tasks live in
[06-compatibility.md](stages/06-compatibility.md). Session-local helper
scripts and historical logs are optional evidence, not prerequisites to
reproduce the commands.

## Schema changes

After changing shared DDL or overrides:

```sh
go generate ./domain/schema/...
```

This regenerates triggers and PostgreSQL DDL. For only PostgreSQL output,
use `go generate ./domain/schema/postgresql.go`. Freshness tests must pass.
Changes to shared column types also require the applicable export/import
regeneration and legacy-format regression tests (D30), even though running
model import/export on PostgreSQL is deferred.

Never silently recreate a live database after a schema mismatch. Edits to the
base schema files require explicit recreation of disposable PoC instances;
inspect the target and get approval for destructive operations.

## Server and credentials

[Stage 1](stages/01-provision.md) owns provisioning, TLS recreation and
disk-use details. It records a prior disk-full incident and the mitigations.
The existing server has a limited connection budget; test-pool limits do
not prove enough capacity for arbitrary model counts or controller HA.

Use explicit controller/model targets because the Juju clients share local
state. Test schemas must not overlap live controller/model schemas (N9,
D20). Inspect owned schemas before cleanup; never drop all `juju_*` schemas
on an unverified target. Do not expose credentials in logs, benchmark
artifacts or process arguments.
