# dqlite controller HA rejoin investigation

## Result (2026-12-09)

The three-node `bench-dqlite` PoC at `25819a65ce24a1e02f98f692e1134fa081268cdc`
continued to serve workload traffic after losing its original leader.
The replacement controller unit, `controller/1`, ran its leadership
and status hooks but Juju reported it as `lost`. Restarting
`jujuagentd-machine-1.service` on that VM restored `active`/`idle`
status and stopped the observed deleted-model retry loop on node 1.
That is manual recovery, not a pass of the unassisted rejoin gate.
The cause of either symptom, and whether they share a cause, remain open.

## Evidence

All times are UTC on 2026-12-09. Machines 0, 1, and 2 were
`juju-7bd905-0`, `juju-7bd905-1`, and `juju-7bd905-2`, respectively.
The PostgreSQL-backed control completed the same controller stop/rejoin
exercise without a persistent `lost` unit; its database remained up.
See [Stage 10](../stages/10-ha.md#controller-ha-execution-2026-12-09).

| Time | Observation |
|---|---|
| 16:10:01 | Machine 0 (both controller application leader and dqlite Raft leader) confirmed stopped. |
| 16:10:05–16:10:30 | Node 1 logged a missing dqlite leader, canceled presence writes, and a dying change stream. At 16:10:30 the `controller-presence` manifold began logging `bad catacomb Kill: other catacomb's ErrDying`. |
| 16:10:27–16:10:37 | A workload config write was acknowledged and converged. At 16:10:36, `controller/1` took over leadership and ran `leader-elected`; its agent status nevertheless became `lost`. Successful `update-status` hooks continued during the affected window. |
| 16:13:14 | Machine 0's agent started again after the 180 s healthy-takeover gate expired. Its API served a workload request and a fresh write converged. `controller/1` still showed `lost` despite all three machines running. |
| 16:16:23 | Cleanup removed pilot model `scale-b6eb0ff5e54f49bb-2` (`1ba13cd3-48c1-4eb9-8f89-da40dda3a825`). Nodes 0 and 2 logged database deletion and API connection closure. The model was absent from inventory. |
| 16:16:26–16:27:38 | Node 1 repeatedly started and stopped change-stream and provider-tracker workers for the removed model. Node 2 logged `charm-revisioner` errors (`no such table: model`), but those messages do not identify a namespace. |
| 16:27:40–16:31 | The user restarted machine 1's agent. The unit connected to node 2 at 16:27:47. The captured status showed all three units `active`/`idle`. Node 1 had no more retries for the deleted UUID in the captured window, but node 2 still logged `no such table: model` through 16:30:02. |

The presence failure predates model deletion by almost six minutes.
The later retry loop therefore cannot explain the initial `lost` status.
Restarting the machine agent recreates multiple workers and the unit's
API connection, so recovery does not isolate a particular worker.

## Source leads and next checks

- At the pinned revision, `internal/worker/controllerpresence/worker.go`
  subscribes to remote API changes and stops and re-creates connection
  trackers when the remote set changes. Trace the old tracker's cleanup
  and the unit's API presence registration across leader loss. Check
  which controller owns the live unit API connection, whether a stale
  cleanup cleared its presence, and where the foreign `ErrDying`
  originated. The log errors alone do not prove causation.
- `internal/worker/dbaccessor/worker.go` checks namespace registration
  before a new database open on its request path. Check which consumers
  still hold an existing tracker or model worker after namespace
  removal, and why retry continues.
- On a disposable reproduction, observe presence before deleting any
  workload model, then destroy a model after the cluster is healthy.
  Keep both axes separate and compare the pinned PoC with stock dqlite
  before attributing either failure to the PoC.

Raw logs are deliberately outside Git at
`~/.local/share/juju-pg-poc/bench-ha-25819-20261209-z0a6wl/investigations/dqlite-ha-rejoin-K5JzDx/`.
The folder contains the three machine logs, unit logs, service journals,
and captured status for 16:08–16:31 UTC.

## Eight-model benchmark preflight (16:38 UTC)

All three units reported `active`/`idle`, and the CLI listed three API
endpoints. Machine 0 was the Raft leader. Nodes 0 and 1 had no matching
errors in a two-minute sample, but node 2 was still logging
`charm-revisioner` failures about every two minutes. Its dependency
engine showed the `charm-revisioner` for the *other* removed pilot
model (`1e5dff55-366a-4e7c-8d8b-11001153c774`) stuck in `starting`
after 26 starts. The controller model's revisioner was running.
No new workload was started against that residual state.

The user approved a targeted restart of node 2 while node 0 held
Raft leadership. Captured the node's logs and dependency report first,
then restarted `jujuagentd-machine-2.service` at 16:40:27 UTC. Node 2
served the controller API again, and neither deleted model UUID
appeared in its dependency report. By 16:42:54 UTC all three units
were still `active`/`idle` and node 2's logs had shown no recurrence
over a full pre-restart retry interval. Private before/after evidence
is in `investigations/dqlite-node2-recovery-6VxOE7/` under the same
benchmark artifact root. This was manual recovery; it does not prove
the teardown or rejoin behavior is fixed.

## Recurrence after ordinary eight-model teardown

The [eight-model run](../stages/10-ha.md#eight-model-dqlite-run-2026-12-09)
completed with no controller fault during the run. The workload fully
converged, then all eight models and their LXD instances were removed
normally. Neither `no such table: model` nor `ErrDying` appeared in the
three machine logs from run start to teardown. After teardown, node 0
repeatedly logged `charm-revisioner` missing-table errors. Its dependency
report still listed the model workers for workload models 1, 2, and 6
with revisioners repeatedly starting. All controller units still showed
`active`/`idle`.

The retry symptom can recur on teardown without another induced
controller failure. This does not establish that the earlier fault
played no role in cluster state, or explain the original `lost` status.
The benchmark evidence directory retains the node logs filtered for
these errors, node 0's dependency report, and matching model receipts.

### Retained teardown specimen (18:47 UTC)

The 16-model preflight still showed all three units `active`/`idle`
and no workload models in Juju inventory. Node 0 remained the dqlite
Raft leader and logged 189 `no such table: model` errors from 17:11:03
(while teardown was in progress) through 18:47:15. Its dependency
report still listed `charm-revisioner` in `starting` for each of the
three deleted models, after 63, 64, and 64 starts for models 2, 6, and
1, respectively. Node 1 retained a model worker for model 1 but its
revisioner was stopped; nodes 1 and 2 had no matching errors in this
capture. Model inventory and controller-unit health alone did not
detect the stale workers.

At the pinned revision, `internal/worker/modelworkermanager/modelworkermanager.go`
consumes `WatchActivatedModels` and calls `StopAndRemoveWorker` once
the watched model is dead or its lookup returns a non-retryable error.
Check whether node 0 received the terminal event for each UUID,
and what the lookup returned on any event it received. The retained
worker reports do not distinguish a missed event, a lookup retry, or
a failure to stop the worker.

Private evidence is in `investigations/dqlite-eight-model-teardown-FdOy3y/`
under the benchmark artifact root. It includes 17:09–18:47 UTC machine
and unit logs, service journals, dependency reports for all three nodes,
and the model receipts and inventory. The user asked to preserve the
live specimen. No node was restarted and the 16-model run was not
started.

For a fresh upstream control, use the
[stock 4.1 reproducer handoff](stock-41-dqlite-ha-reproducer.md).

At 19:06 UTC, the user requested a shutdown. Captured one last
dependency report from each controller, then gracefully stopped all
three `bench-dqlite` VMs without deleting them. The in-memory worker
state is no longer live; the disks and the captured evidence remain.
The final reports and shutdown log are in
`investigations/dqlite-shutdown-KUigEE/` under the benchmark artifact
root.
