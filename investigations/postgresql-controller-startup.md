# Investigation: PostgreSQL controller startup and rejoin

Status: **deferred investigation**, recorded 2026-12-16. No further
investigation, reproduction, or implementation is authorized by this
record. This is a PoC runtime question related to Stage 10 controller
join and loss/rejoin, not an accepted fix or an upstream assignment.

## Observation

During a PostgreSQL-backed HA benchmark pilot, two controller units were
added to a retained single-controller deployment at PoC revision
`e61b01df84`. Controller 2's machine and unit reported started and
active/idle, but its API server never listened on port 17070. Controller
1 logged connection refusals to it before and throughout the trials.
The deployment used three Juju controller VMs and a separate replicated
PostgreSQL cluster. The [benchmark record](../benchmarks/README.md#postgresql-dummy-load-pilot-with-one-api-server-missing-2026-12-16)
contains the timing and health caveats.

The dependency engine showed `http-server-args` waiting on
`is-bootstrap-flag`, while the bootstrap worker repeatedly failed with
`missing APIPort not valid`. At the running revision,
`bootstrapStartupValues` captures the controller agent info when the
dependency engine is constructed; bootstrap validation requires the API
port before checking whether bootstrap is actually needed. The persisted
agent configuration later contained port 17070. Controller 1's
`machine-converter` bounced its agent during startup; controller 2's
logs showed no equivalent bounce. These observations are consistent
with stale captured startup values, but do not establish why controller
2 did not bounce or how its configuration acquired the port.

Restarting only controller 2's agent restored its API listener. All
three ports responded, controller 2 served successful authenticated
requests, and the PostgreSQL primary and replicas remained healthy.
The relevant startup and converter code was unchanged at local PoC head
`8458846083`. This is a recovery, not a root-cause fix. The pilot results
remain two-serving-controller diagnostics, not a healthy HA comparison.

The observed failure followed **adding a controller unit**; it has not
been shown to follow shutdown and restart of an already healthy
controller. Investigate both startup and rejoin without assuming they
share a cause. An earlier PostgreSQL stop/rejoin pilot recovered, but
did not establish full HA acceptance; see
[Stage 10](../stages/10-ha.md#tasks).

## Reproduction outline for later

1. Select an approved disposable PostgreSQL-backed PoC deployment and
   pinned build; record topology, revisions, agent hashes and database
   health. Keep the PostgreSQL host running. Decide bounded readiness
   waits and recovery steps before inducing any fault.
2. From a healthy single-controller deployment, add two controller
   units using Juju 4's `add-unit`. Capture agent startup and
   machine-converter logs, dependency-engine states and the timing of
   controller-info availability without exposing credentials. Check each
   API listener and a successful authenticated request directly to each
   controller; unit and machine status alone are insufficient. Repeat
   on fresh deployments if the symptom is timing-dependent.
3. Separately, with three verified serving controllers, stop and
   restart one Juju controller node at a time while the other controllers
   and PostgreSQL stay healthy. Observe the same readiness and startup
   evidence, plus whether an actual model mutation still works and
   converges after rejoin. Do not equate an agent restart with a full
   node stop/rejoin.
4. Compare successful and failed sequences: when controller agent info
   is written, what startup values are captured, whether converter or
   config-watcher bounces occur, and why bootstrap validation blocks a
   non-bootstrap controller. Establish whether the behavior is shared
   with dqlite or specific to the PoC before assigning ownership.

Preserve evidence before any recovery restart. If a node fails to return
within the agreed bound, stop the experiment, record its state, and
follow the agreed recovery procedure. Do not publish agent configuration,
database URLs, credentials, or raw logs without sanitization. Design and
implementation of a fix require a separate decision and authorization.
Before further HA benchmarks, strengthen readiness checks so every
controller must demonstrate authenticated API service; this does not
replace Stage 10's lease, watcher, and loss/rejoin acceptance.
