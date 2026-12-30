# Stage 11: deferred capabilities (not an execution stage)

Do not implement these opportunistically while making the PoC functional.
Record new evidence against the relevant item; a future task needs scope
and acceptance criteria first.

- PostgreSQL model import/export (D40): X21 FK deferral, modelimport
  backend-specific test SQL, and the `allocate_public_ip` export-type gap.
  Shared 4.1 fixes still require upstream import/export regression tests.
- Inception: a dqlite controller deploys PostgreSQL, then migrates via
  model export/import or a schema-aware copy.
- [Controller-charm relation](#11-controller-relation), secret-backed
  credentials and rotation. The current connection-source seam (N2) is
  required, not deferred.
- Restore onto existing PostgreSQL schemas (D23).
- Automatic controller teardown cleanup: remove the controller's persistent
  namespaces so a fresh bootstrap can reuse the database without a collision.
  See [11-controller-teardown](#11-controller-teardown).
- PostgreSQL-primary failover and endpoint/reconnection experiments.
  Stage 10 tests Juju controller loss, not database failover. Read-replica
  routing is outside this PoC.
- [PostgreSQL connection scaling](#11-postgresql-connection-scaling):
  bound the server-side connection budget as model counts grow.
- [PostgreSQL planner statistics](#11-postgresql-planner-statistics):
  give new model schemas useful statistics by default.
- Concurrency/stream alternatives and performance optimisation
  ([ANALYSIS.md section 10](../ANALYSIS.md#10-concurrency-alternatives-post-poc)).
  Benchmarking the current implementation is in scope in Stage 9.
- READ COMMITTED everywhere experiment: run every Juju transaction at
  READ COMMITTED instead of SERIALIZABLE (D7), and measure what breaks
  and what it gains.
  - Why: SSI predicate (SIRead) locks share one server-wide table
    (`max_pred_locks_per_transaction` × MaxBackends; 8,768 targets on
    the PoC server). In 08-delete-locks, two SERIALIZABLE readers that
    each read every table of one model schema exhausted it (53200) with
    no schema changes running. A long SERIALIZABLE transaction also keeps
    the SIRead locks of every SERIALIZABLE transaction that commits while
    it runs, across all schemas. READ COMMITTED takes no predicate locks
    and needs no 40001 retries. The D47 delete and schema `Ensure`
    already run at READ COMMITTED (D53, DIALECT.md X43).
  - Trial: the default isolation is one connection parameter
    (`default_transaction_isolation` in `internal/database/postgresql/driver.go`).
  - Risk: dqlite has one writer, so domain code may rely on read-then-write
    sequences being atomic: check-then-insert, uniqueness checks not
    backed by a constraint, counters and lost updates. At READ COMMITTED
    these become races. Existing tests are mostly single-threaded, so a
    green run proves little.
  - Scope it with: an audit of domain state methods for read-then-write
    paths and their fixes (`SELECT ... FOR UPDATE`, constraints,
    `ON CONFLICT`); concurrent stress tests of contended operations; a
    check that change_log ordering (D7's per-namespace advisory lock)
    still holds; and Stage 9 benchmark comparisons of throughput, retry
    rate and peak SIRead/heavyweight locks. Compare with the mixed option
    (READ COMMITTED or `READ ONLY DEFERRABLE` for pure reads only).
- Parallel PostgreSQL test packages and setup cost: moved to Stage 6
  task 06-test-speed (2026-11-05, N16).
- Actual sharding across databases/clusters. D3's placement indirection
  already belongs to the PoC; only using it for sharding is deferred.
- Continuous dual-backend CI infrastructure and PostgreSQL tracing. The
  selection it runs is N16's full level; until CI exists, run the smoke
  and readiness levels manually (Stage 6 task 06-test-levels).
  Generated-schema freshness tests are still required.
- Upstream sqlair dialect support replacing driver workarounds (D5).
  Planned in
  [`sqlair-placeholders`](../investigations/sqlair-placeholders.md).

U11 cross-model secrets is not deferred: its dedicated task gates the
functional milestone. Upstream 4.1 fix extraction is ongoing, not Stage 11.

## 11-postgresql-connection-scaling

See the [Stage 10 measurements](10-ha.md#postgresql-connection-budget-at-scale).
**Discuss with the PostgreSQL team:** On this charm deployment, the
default `max_connections=112` was exhausted while adding workload model
11 with three Juju controllers, before the timed concurrent load began.
Raising `experimental-max-connections` to 224 let the retry complete
(163 sampled sessions at peak). Ask whether increasing this setting is
a supported production sizing practice, what headroom and resource costs
to plan for, and when Juju should instead retain fewer idle connections
or share a bounded connection budget across models. Treat the
experimental setting as a benchmark workaround until its intended use
is confirmed.

The timed sweep intentionally exercised all models concurrently at its
highest client count. That may exceed typical concurrency, but total
session counts do not show how many connections were active versus idle.
Measure that split during setup, steady load, and quiet periods before
choosing a pooling or server-sizing strategy.

Define a connection budget per PostgreSQL server, with room for
administration and recovery. Measure how much demand comes from idle
per-namespace pools versus active work at 100 models before moving
toward 1,000. Compare tighter idle limits and reclamation, bounded
pooling across namespaces, and a server-side connection pooler. Measure
server sessions, pool wait times, throughput, tail latency, and errors
for both steady workloads and model churn.

The current driver sets a namespace-specific `search_path` on each
connection. Before adopting transaction pooling (for example,
PgBouncer), verify namespace isolation, prepared statements, transaction
settings, and any other session-scoped behavior. A candidate must keep
server sessions within budget without moving the failure to unbounded
client waits. No pooling design has been selected.

## 11-postgresql-planner-statistics

Status: proposed. No automatic trigger, threshold change or charm action is
selected. Agree on the operational design before implementation.

Decide how PostgreSQL-backed models get useful planner statistics by
default. In the [status investigation](../investigations/dqlite-ha-write-performance.md#targeted-postgresql-analyze-corrects-the-status-plans),
several small tables had never been analyzed. A schema-scoped `ANALYZE`
corrected the row estimates and stopped both status queries from
triggering JIT without disabling it. The
[normal PoC workload](../investigations/dqlite-ha-write-performance.md#normal-postgresql-poc-after-analyze)
also improved with last-login recording enabled.

- Establish when auto-analyze is sufficient. The observed default is
  50 modifications plus 10% of estimated table rows, **per table**, not
  per model. Compare a newly populated small model with a growing and
  a steady-state larger model. Check that hot tables get refreshed as
  expected and whether low-churn or empty join inputs still distort
  plans. Do not choose a default based only on the small benchmark.
- Evaluate a model setup or other lifecycle trigger for the initial
  schema-scoped `ANALYZE`. Compare analyzing at schema creation with
  waiting until initial model data is present; test whether the
  resulting statistics stay useful as the model grows. Measure plan
  estimates and JIT, status latency, setup cost, and impact on writes
  and concurrent model creation under controller HA.
- Consider a controller charm action as an explicit operator fallback
  for existing models or recovery, not a substitute for good defaults.
  Decide ownership and permissions, which schemas an operator may
  target, how to report progress and errors, and how to avoid duplicate
  maintenance across HA controllers.

## 11-controller-relation

Status: long-term direction from the user, 2026-12-30. Not designed or
scheduled.

The controller should get its database from a relation on the
`juju-controller` charm, instead of from `db-url` at bootstrap. Removing the
relation should then lead to the database being cleaned up. The charm already
takes object storage this way, through its optional `s3-backend` endpoint
(`juju/juju-controller` `f1b888ba5c`); it has no database endpoint yet.

**Removing the relation does not delete data today**, by design; see
[below](#what-the-postgresql-charm-does-with-old-data). That protects against
an accidental `remove-relation`, but cleanup needs a separate, deliberate
step.

To settle before designing it:

- **Who drops the schemas.** Either Juju does, before it loses its
  credentials, or the PostgreSQL charm does on an explicit request.
- **How deleting differs from detaching.** Removing the relation from a live
  controller should not silently destroy its data.
- **Whether `destroy-controller` runs the relation hooks at all.** It ends
  with the client deleting the controller's machine, so the charm may never
  see `relation-broken`.
- **How the first bootstrap gets a database.** The relation can only exist
  once a controller is running. The inception item above is one answer.
- **Reusing the database.** Bootstrap refuses existing schemas (D23), so data
  left by an earlier relation blocks it.

### What the PostgreSQL charm does with old data

Checked on 2026-12-30 in the published
[Charmed PostgreSQL 16 docs](https://canonical-charmed-postgresql-single-kernel.readthedocs-hosted.com/16/)
and in the source: `canonical/postgresql-operator` `16/edge` at `38b3d6a1df`
and `canonical/postgresql-single-kernel-library` `16/edge` at `473f9f2e6b`.
None of it was tried on our server.

**The charm has no mechanism for deleting a database.** No action, config
option or relation field does it, and the source contains no `DROP DATABASE`
or `DROP SCHEMA`. Keeping the data is documented:

- [Users](https://canonical-charmed-postgresql-single-kernel.readthedocs-hosted.com/16/explanation/users/):
  removing the relation removes the user, but "DB data stays in place and can
  be reused on re-created relations (using new user credentials)".
- The [tutorial](https://canonical-charmed-postgresql-single-kernel.readthedocs-hosted.com/16/tutorial/)
  removes and recreates a relation to show that the data is still there. An
  integration test in the library checks the same thing.

Reuse works because of who owns what
([roles](https://canonical-charmed-postgresql-single-kernel.readthedocs-hosted.com/16/explanation/roles/)).
The relation's user is switched at login to `charmed_<database>_owner`, which
owns every object in the database and outlives the relation. A new relation
asking for the same `database-name` gets the existing database and the same
owner role. The database itself belongs to `charmed_databases_owner`, so a
normal relation user can drop its schemas but not the database.

That leaves these ways to clean up:

| Way | Who can do it | Notes |
|---|---|---|
| Drop the `juju_*` schemas | Any relation user for that database | What `drop-juju-schemas.py` does. Works after the original relation has gone: relate `data-integrator` with the same `database-name` for new credentials. |
| `DROP DATABASE` in `psql` | The `operator` user on the PostgreSQL unit | The tutorial does this for a sample database. It fails while anyone is connected. A new relation should then create the database again, from reading the code. |
| Remove the PostgreSQL application and its storage | The Juju admin of that model | Deletes every database on the server, so only for a dedicated one. |

For the relation design, this means:

- Juju can clean up after itself by dropping its schemas before the relation
  goes, with no change to the PostgreSQL charm. The empty database stays.
- Removing the database too needs a new feature in the charm. No existing
  request for one turned up in a brief issue search.
- Never drop the `public` schema. The charm keeps a role setup function
  there, and without it every later relation to that database fails
  (canonical/postgresql-operator#1749, open). `drop-juju-schemas.py` leaves
  it alone.
- Close Juju's connections before removing the relation.
  canonical/postgresql-operator#2098 (open) reports the charm's
  `relation-broken` hook hanging behind an open transaction. The report is
  about a superuser client that owned its own tables. Juju's tables belong
  to the owner role, so it may not be affected.

## 11-controller-teardown

Status: desired future work, recorded 2026-11-12 UTC, and seen again on 4.2
on 2026-12-30. Not required for the PoC while the explicit cleanup script
remains available. The [controller relation](#11-controller-relation) is
expected to own this in the long run, so do not build a separate mechanism
into `destroy-controller` for the PoC.

Destroying a model drops its schema. The two controller-owned schemas stay
because the database worker refuses to delete the controller's own namespace
(`internal/worker/dbaccessor/pgworker.go`), and nothing is left running to do
it once the client deletes the machine.

Controller teardown, for example `destroy-controller`, should remove all
collections/namespaces belonging to that controller, including its
controller schema, controller-model schema, other model schemas and
namespace registry state. A fresh bootstrap against the same PostgreSQL
database should then succeed without a schema collision or manual cleanup.
Preserve the hosting database, extension objects and unrelated data.

The [post-destroy validation](09-bootstrap.md#post-destroy-postgresql-validation-2026-11-12-utc)
found the four workload schemas gone but both controller-owned schemas
still present. This is the motivating observation, not an implemented fix.

Future acceptance: bootstrap with multiple models, complete controller
teardown, verify no controller-owned namespaces or objects remain, and
bootstrap a fresh controller against the same database without invoking
the cleanup script. Check unrelated objects survive and interrupted cleanup
can be retried safely, with incomplete cleanup reported explicitly.

PoC workaround: retain `scripts/postgresql-poc/drop-juju-schemas.py` (D52).
With no options it inventories the database; `--controller UUID` selects
that controller's schemas for cleanup after ownership and stopped-instance
checks, with explicit confirmation. Run it separately against approved
targets when necessary. Do not make bootstrap silently drop existing state.
