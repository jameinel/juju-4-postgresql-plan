# Database connection management proposal

Status: outline for review, 2026-12-10. This is a separate future step;
no shared-health or shared-budget implementation is approved.

## Motivation

Each tracked namespace has a per-controller `database/sql` pool. The
local default permits two open and two idle connections per model
pool; the controller pool remains separate at three.
Each tracker also checks its database every ten seconds. On PostgreSQL,
the check tests schema existence as well as connectivity.

With three controllers and many models, pool capacity and idle sessions
multiply across controllers. The HA benchmark exhausted a 112-connection
PostgreSQL server during setup; see the
[connection scaling record](../stages/11-future-work.md#11-postgresql-connection-scaling).
Similar tracker behaviour exists for dqlite, although server connection
limits make the PostgreSQL case more urgent.

## Separate, coarse PoC control

Implemented in `pg-poc/08-dbaccessor` at `e61b01df84`: the
controller setting `model-db-max-connections` applies to each model pool
on each controller, for both PostgreSQL and dqlite. It requires a positive
integer and sets both the open and idle limits. That commit defaulted to 3;
commit `fc5185b55a` reduces the model default to 2. The controller namespace
retains its separate 3-connection limit.

Bootstrap persists the default as controller configuration. Controllers
bootstrapped with the earlier default therefore retain 3 after an upgrade;
set the value explicitly to 2 on those controllers to change it. An explicit
configured value is not replaced when the compiled default changes.

After deploying the new agent binary, compare limits without another
rebuild:

```sh
juju controller-config model-db-max-connections=2
juju controller-config model-db-max-connections=3
```

Each controller watches the setting downstream of dbaccessor and applies
changes to existing and subsequently opened or reopened model pools.
During startup, pools use the default until the watcher loads the
setting; after a reduction, active connections can temporarily exceed
the new limit until returned. This is not a per-model override or an
aggregate cap across pools or controllers, and it does not change the
existing namespace health checks.

Validation in this worktree: race-enabled affected-package and manifold
tests; watcher/config update and pool-lifecycle tests; a PostgreSQL
tracker test in a uniquely named temporary schema; dqlite dbaccessor
integration tests; bounded stress; and full static analysis (excluding
unavailable `govulncheck`). The PostgreSQL test schema was cleaned up.
The [Stage 10 live test](../stages/10-ha.md#live-postgresql-model-pool-reduction-2026-12-10)
verified the CLI-to-running-HA-controller reduction from 3 to 2. A
matched 16-model sweep used 30.1% fewer peak database sessions without
a consistent throughput penalty. The [limit-1 follow-up](../stages/10-ha.md#one-connection-per-model-2026-12-11-utc)
also passed the live reduction and 16-model sweep, peaking at 74
server-wide database sessions versus 166 at limit 3.

For the default change, affected package tests passed with
`-race`, as did a real PostgreSQL tracker test using its own temporary
schema. Bounded race stress completed 34 runs without failure. Full static
analysis passed, with `govulncheck` unavailable.

## Proposed work for review

1. **Separate connectivity from namespace lifecycle.** Investigate one
   endpoint health check per controller instead of polling each model.
   Preserve per-pool recovery and transaction error handling: a healthy
   endpoint does not prove that every connection or namespace is usable.
2. **Retire trackers from controller state.** Investigate watching model
   or namespace removal in the controller database and stopping the
   corresponding tracker on every controller. Subscribe before taking
   the initial inventory; reconcile on startup and after reconnect so
   missed events do not leave stale trackers. Account for creation,
   failed creation, migration, deletion and re-registration races.
3. **Handle unexpected namespace loss.** A missing PostgreSQL schema for
   a still-registered namespace is an error, not normal model removal.
   Decide how to detect and surface it without silently recreating state
   or turning unrelated SQL errors into `ErrDBDead`. Keep the controller
   namespace's distinct failure semantics.
4. **Investigate bounded connection sharing.** Compare a fair,
   cancellation-aware per-controller budget with namespace-specific
   pools, a shared physical pool, and an external pooler. Account for
   idle-connection reclamation, admin and bootstrap connections, shutdown
   and live limit reductions. Keep the whole-controller pool isolated
   from the per-model pools and their budget. A local budget is not a
   server-wide limit across HA controllers or separate Juju deployments.
5. **Decide backend scope and defaults.** Inspect dqlite and PostgreSQL
   lifecycle and failure contracts before deciding which changes can be
   shared. Consider separate idle and open limits, and possible
   per-model overrides, only if measurements justify them. No default
   aggregate budget is selected.

Avoid dependency cycles: the controller database and its watcher
infrastructure depend on dbaccessor, so a watcher consuming controller
state cannot be a prerequisite for starting that same dbaccessor.
Preserve PostgreSQL namespace isolation, role, transaction settings and
prepared-statement behaviour if physical connections are shared.

## Shared physical model pool: evaluation

PostgreSQL model namespaces are schemas in the same database, not separate
databases. Today `Placement.OpenNamespace` creates a `database/sql` pool per
namespace and binds `search_path` when each connection opens. PostgreSQL does
not require those physical connections to be permanently model-specific, so a
shared pool for model transactions is worth prototyping. It must remain
separate from the controller pool.

One candidate is to acquire a connection for each transaction and set a
properly quoted schema using transaction-local `search_path` before executing
any model SQL. Both SQLair and standard SQL transaction paths, migrations,
schema existence checks, and any direct database operations need auditing.
Test isolation across model switches, rollback, cancellation, connection
failure, schema deletion and recreation, and prepared-statement or plan-cache
reuse. Preserve the PostgreSQL login role, SERIALIZABLE isolation and UTC;
`RESET ROLE` and `DISCARD ALL` are not safe generic cleanup mechanisms here.
Trackers may still be needed for namespace lifecycle and failure handling even
if they no longer own physical pools.

Compare this against a global admission budget over separate pools. A token
budget alone cannot bound physical sessions if idle connections retain tokens,
and idle model pools can otherwise starve active ones. Either design needs
cancellation-aware fairness, bounded waits, churn and shutdown handling, and
measurements at realistic HA model counts. A per-controller cap does not by
itself cap all controllers or other PostgreSQL clients. Pool sharing is a
proposal for review, not an approved change or a chosen default budget.

## Validation and decisions

- Test initial watcher readiness, deletion on another controller,
  reconnect and missed events, re-registration, migration, concurrent
  use/deletion, and unexpected namespace loss. Preserve `ErrDBDead` and
  controller-namespace semantics where appropriate.
- Exercise database outages, individual connection failures, recovery,
  cancellation, saturation, fairness and shutdown under race/stress.
  Verify real dqlite and PostgreSQL behaviour for any shared changes.
- Measure active and idle server sessions, connection churn, queue wait
  time, throughput, tail latency and errors during setup, steady load,
  quiet periods and model churn. Compare 2 and 3 connections per
  namespace, then evaluate aggregate budgets at increasing model counts.
- Before implementation, agree the watcher/reconciliation contract,
  failure semantics, backend scope, connection-accounting boundaries,
  operational controls and acceptance thresholds.
