# Stage 11: deferred capabilities (not an execution stage)

Do not implement these opportunistically while making the PoC functional.
Record new evidence against the relevant item; a future task needs scope
and acceptance criteria first.

- [Model migration between dqlite and PostgreSQL](#11-model-migration) (D40).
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

## 11-model-migration

**Proposed, 2026-12-30.** D40 still defers implementation. Move one workload
model between two fresh controllers with `juju migrate`, not a controller
database in place (D51). Start with the same 4.2 PoC build on both sides to
isolate backend differences from Juju version changes.

### What already exists

The source still drives migration. In 3.6 (`edd1441dc2ef`),
`internal/worker/migrationmaster/worker.go:transferModel` called `Export`
and sent a serialized model description to the target's `Import`. Both
4.1 (`fe1be69516`) and 4.2 (`a6056f4a692f`) already use this newer path:

1. The source calls `ExportService.Export` in
   `internal/worker/migrationmaster/envelope.go:assembleEnvelope` and sends
   versioned model rows and controller information via `ImportV2`. It does
   not send a SQL dump or choose the target's insert order.
2. On the target, `apiserver/facades/controller/migrationtarget/migrationtarget.go`
   (`APIV8.importGuard`) decodes and transforms the payload before writing.
   `domain/modelimport/registered.go` on 4.2 adds the 4.1.0 to 4.2.0 step.
   This deals with Juju versions, not differences between database engines.
3. `internal/migration/migration.go:ImportModel` applies controller data,
   remaps secret backend references and calls the generated model importer.
   Reuse the existing binary transfer, activation and abort paths. A fix to
   target insert order does not require a new source or wire format.

In the [4.1 experiment](09-bootstrap.md#dqlite-d54-and-cross-controller-continuation-2026-12-05)
both dry runs passed. Import into PostgreSQL failed on the SQLite `PRAGMA`;
the source recovered and the target schema was removed. A different model
moved to dqlite and propagated secret changes, but relation status was
inconsistent. This was not a round trip. No live 4.2 migration was run.

### Proposed work and gates

1. **Generate parent-first inserts (X21).** Assume the schema ordering in
   [juju/juju#23907](https://github.com/juju/juju/pull/23907), already in
   the PoC. It orders definitions, not imports: `generate/modelimport/main.go`
   sorts table names alphabetically, so `provider_space` precedes `space`.
   On `0361fde892`, SQLite metadata and the generated PostgreSQL DDL agreed
   on all 337 foreign key child/parent pairs counting multiplicity. Among
   245 generated insert targets, 111 distinct pairs were child-first, with
   no cycles or self-references. Schema creation order satisfied every key.
   Derive a deterministic order from the generator's in-memory schema,
   verify dependencies including target-owned parents, and fail generation
   on cycles or self-references pending an explicit design. Remove the
   `PRAGMA` from `generate/modelimport/import.tmpl` only with that guarantee.
   Keep one transaction and immediate checks on both backends. Prove a
   missing parent rolls back earlier inserts. No need to change PostgreSQL
   foreign keys to `DEFERRABLE` for the observed graph.
2. **Scope `allocate_public_ip` separately upstream (X25).** The domain
   uses `*bool`, but the SQLite `STRICT` table uses `INT`, the generated
   4.1 and 4.2 payloads use `*int64`, and the PoC uses PostgreSQL `BOOLEAN`.
   Keep `STRICT` (it rejects `BOOLEAN`); agree the stored and exported
   representations before changing either. Preserve unset, false and true
   through reads, writes and legacy payloads. Verify on SQLite and real
   dqlite independently of migration, then reconcile the PoC override and
   check both transfer directions. See [schema candidates X25 and X31](../UPSTREAM-CANDIDATES.md#schema).
3. **Check fidelity before claiming compatibility.** Exercise ordered tags,
   spaces and zones (X31); table ordering does not preserve row order.
   Check that importing `schema` rows with `ON CONFLICT DO NOTHING` leaves
   the target's own patch history intact after restart. These are risks to
   verify, not observed migration failures. Port SQLite-only `typeof()`
   assertions and trigger fixtures without dropping failure coverage in
   `domain/modelimport/...` and `internal/migration`; run those and
   `domain/export/...` on both backends.
4. **Migrate the same populated model dqlite to PostgreSQL and back.**
   At each hop verify UUID, agent reconnection, workload and storage,
   constraints, offers and relation status, and secret rotation and
   revocation. Add a unit and change configuration to prove new writes
   work. Verify source cleanup. Force a pre-activation failure, check the
   source remains usable and target claim and schema disappear, then retry
   the same UUID. Separately exercise a stock 4.1 dqlite source into 4.2
   PostgreSQL to cover the existing version transform, not a downgrade.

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
