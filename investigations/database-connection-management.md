# Database connection management proposal

Status: outline for review, 2026-12-10. This is a separate future step;
no shared-health or shared-budget implementation is approved.

## Motivation

Each tracked namespace has a per-controller `database/sql` pool. The
current default permits three open and three idle connections per pool.
Each tracker also checks its database every ten seconds. On PostgreSQL,
the check tests schema existence as well as connectivity.

With three controllers and many models, pool capacity and idle sessions
multiply across controllers. The HA benchmark exhausted a 112-connection
PostgreSQL server during setup; see the
[connection scaling record](../stages/11-future-work.md#11-postgresql-connection-scaling).
Similar tracker behaviour exists for dqlite, although server connection
limits make the PostgreSQL case more urgent.

## Separate, coarse PoC control

Implemented locally in `pg-poc/08-dbaccessor` at `e61b01df84`: the
controller setting `model-db-max-connections` applies to each model pool
on each controller, for both PostgreSQL and dqlite. It defaults to 3, requires
a positive integer, and sets both the open and idle limits. The
controller namespace retains its separate 3-connection limit.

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
