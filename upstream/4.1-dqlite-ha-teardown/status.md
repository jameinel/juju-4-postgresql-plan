# Stock 4.1 HA model teardown reproduction

## Current state

- Owner/session: `f17415ed-fce5-4bac-9da3-7ad9704939a2`.
- State: reproduced with one model and one charm unit; issue published and
  test controllers destroyed.
- Branch: `4.1-dqlite-ha-teardown`; worktree:
  `.worktrees/4.1-dqlite-ha-teardown`.
- Stock reproduction base: `11bc591cad40ddbaba5e41cf28c0cdd2f4d517ce`.
  Refreshed upstream 4.1 on 2026-12-09:
  `a004fed2affe3dde1c17d5d805a774f1cbad6ee4`; the pinned stock
  reproduction base is its ancestor. The earlier pin is required for the
  documented comparison; record a newer trial separately if performed.
- PR: none. Issue: https://github.com/juju/juju/issues/24100
  ([approved body](issue.md)).
- Issue title: `Destroyed models retain retrying workers on a
  three-node dqlite controller`; destination: `juju/juju` issues.
- Head: `11bc591cad40ddbaba5e41cf28c0cdd2f4d517ce`.
- Blockers: none currently identified.
- Next: monitor the issue. A fix remains a separate decision; no code was
  changed.

## Scope and agreement

Reproduce the observed stale model workers on unmodified stock 4.1 and
prepare an evidence-based issue for the coordinator's review. A possible
code fix is a separate decision; do not modify Juju during reproduction.
The user granted an exclusive reservation and host window and approved
three LXD controller containers rather than the investigation's VMs.
Do not alter existing benchmark deployments or PostgreSQL hosting models.
Do not inject controller faults into the first normal-teardown trial.

The full procedure and acceptance are in
[`stock-41-dqlite-ha-reproducer.md`](../../investigations/stock-41-dqlite-ha-reproducer.md).
Record exact environment, revision, binaries, charm, model receipt UUIDs,
convergence, removal, and per-controller worker samples over at least five
minutes. A positive requires a deleted receipt UUID absent from inventory
and its instance gone, yet retained and demonstrably retrying in a
controller worker. A transient or unattributed error is insufficient. A
clean run is only negative under the tested conditions; provisioning or
setup failure is incomplete. A full matching workload is required before
reporting non-reproduction. Keep raw logs private. Any fault/restart trial
requires separate coordinator approval and a separate cluster.

## Prerequisites and constraints

Use the shared `_deps` without replacing it. Verify available memory,
swap activity and pool space before allocating resources, and do not stop
or resize existing workloads. Keep client and agent in a private `GOBIN`;
use a matching stock controller charm. Verify three healthy distinct
controllers, APIs, Raft membership and actual agent hashes before teardown.
The container deviation limits comparisons with the original VM specimen.
Publication requires the exact issue content, destination and action to be
shown and approved; a reproduction alone is not authorization to publish.

## Preflight observation (2026-12-09)

The initial `lxc list` showed `juju-7bd905-{0,1,2}` and
`juju-d91ef6-{0,1,2}` running. A subsequent read-only listing showed all
six stopped. This session issued no LXD stop command. Memory availability
rose from about 21 GiB to 42 GiB; swap remained about 7.1 GiB of 8 GiB.
No benchmark harness process was visible in the process check. The default
pool reported 27.51 GiB used of 57.70 GiB. Stopped specimens have not been
restarted or otherwise modified; their owner and the reason are unverified.
The user confirmed the stops were intentional and authorized continuation.

The pinned clean worktree built with `GOBIN=/home/jameinel/go/bin/4.1-dqlite-ha-teardown
make go-install` using Go 1.27.4. The client reports
`4.1-beta3-ubuntu-amd64`; client SHA-256
`8f36b6aa932b45db33445cbb61822e07640294f04fb6cee081eef824efbbc356`
and agent SHA-256
`adb68b12a03dbc55aac5dac76c668ec765ff4ba696658a08bec22b441d0ffc9a`.
Agent build metadata identifies the pinned revision, a clean tree and
`dqlite,libsqlite3,notest` tags. The shared dqlite archive identifies
`1.18.8@09b5`; SHA-256
`0b6bf36bf47870ffc532b465081699e5d9846043065e8fd23d6a8324ec788927`.
LXD is 6.10.3 LTS; cached 24.04 and 22.04 container images are present.
The host window was reaffirmed; no existing deployment was touched.

At 19:32 UTC the new `stock41-dqlite-ha-repro` controller
`1f720659-1311-459e-8677-f3d38e5c7f86` had three active/idle units,
three advertised API endpoints and three controller members reported as
voters with votes. Its Ubuntu 24.04 LXD containers are
`juju-1a67a3-0`, `juju-1a67a3-1` and `juju-1a67a3-2`, with no explicit
CPU or memory limits in the expanded LXD config. The cached image is
`12a0de07e1683f41b169af0612897eae462efdeb84322281e91724c97e32fe0d`.
All three machine-agent executables have the stock agent SHA-256 above.
Controller charm: Charmhub `juju-controller`, channel `4.1/stable`,
revision 482, SHA-256
`999e27a157d7f279fdf1b016ceb8e1d402c2f31297db333943494a2c259a10fd`.
All three machine dependency reports identified `10.12.45.74:17666` as the
dqlite leader at about 19:39 UTC. This differs from the original three-VM
control.
The planning harness worktree content was Git blob
`be0e3d2817d820e8f7cba466ef723454b47d42ae`; it has unrelated pre-existing
uncommitted changes and was not modified here.

The first trial was started at approximately 19:35 UTC with the pinned
stock client, eight models, serial setup, four co-located units per model,
the split workload, 30 rounds, concurrency 8/4/2/1 and one trial. Private
output and the receipt are under the current session's
`files/ha-repro/juju-scale-o0mhk0sa/`. The command has a 3600-second
outer bound. Setup and convergence have not yet been established.

At 19:43 UTC, the first model's machine and four units had converged;
the second model had been created and its machine was provisioning.
The first machine took 269 seconds to become ready. No APT or Snap proxy
defaults are configured on this stock controller, unlike the earlier
cached benchmark; this is a material setup deviation. The requested
investigation's example bootstraps the built-in `localhost` cloud, which
is a different cloud definition from the user's configured `lxd` cloud.
Read-only inspection confirmed `lxd` has APT and Snap proxy configuration
keys, while `localhost` does not. This session used `localhost` and
therefore did not inherit those defaults. The 22.04 image is
cached, but no cache-hit claim is established. Host memory available was
38 GiB with no sampled swap-in or swap-out; the default pool had about
26 GiB available. The first run remains in progress.
The user chose to continue this `localhost` trial without those proxies.
At 19:55 UTC five models had converged and the sixth was provisioning;
the host had 37 GiB available memory, no sampled swap I/O and about
22 GiB available in the default pool.

At 20:00 UTC the eight-model setup and one complete split-workload sweep
passed, including all final write-settling checks. All three controller
machines were started voting members. Private pre-teardown model inventory,
per-machine dependency reports and UUID-to-instance mapping were saved
under `files/ha-repro/`; the eight receipt UUIDs and instances were
present. Teardown had not yet begun.

Normal serial receipt-scoped teardown completed in 48.3 seconds without
force. At 20:01:42 UTC all eight receipt UUIDs were absent from the model
inventory and all eight mapped workload containers were absent. All three
controller nodes remained started voters. The immediate dependency reports
still contained deleted UUIDs: `a7c027c7-3a89-4c94-8026-7a4327ce4cb4`
on machines 0 and 1, `03b57bf9-5999-4553-8ac6-675d197d4979` on
machines 0 and 1, and `c8c4fc0a-08da-4cd1-8da1-2447e655463d` on machines
1 and 2. At this sample the first UUID's machine-0 charm-revisioner was
starting with start-count 7; the second UUID's machine-1 worker was
starting with start-count 5. Machines 0 and 1 logged repeated
`no such table: model` errors without UUIDs in those lines. These are
provisional observations, not yet proof of persistent UUID-matched retry.
Private logs, journals and reports were saved; the second sample is scheduled
more than five minutes after the first.

At 20:07:25 UTC, 5 minutes 43 seconds after the first sample, all eight
UUIDs and their instances remained absent. All three controller machines
were started voters, and all reported machine 0 as dqlite leader. The
deleted `a7c027c7-3a89-4c94-8026-7a4327ce4cb4` remained on machine 0,
with charm-revisioner start-count rising from 7 to 18. The deleted
`03b57bf9-5999-4553-8ac6-675d197d4979` remained on machine 1, with
start-count rising from 5 to 18. The deleted
`c8c4fc0a-08da-4cd1-8da1-2447e655463d` remained on machine 2, with
charm-revisioner starting at count 17 in the second sample; its first
sample was stopped without a count. Each node logged repeated
`no such table: model` errors, but those error lines did not identify a
model UUID. The UUID-matched rising counts establish persistent retry;
the error lines are corroboration, not independent UUID attribution.
This is a positive result on the pinned stock revision, without any
controller fault or restart. The current upstream tip was not tested.

Source tracing at the pinned revision: the manager consumes
`WatchActivatedModels` and removes a running worker when its `Model`
lookup returns a terminal error or the model is dead
(`internal/worker/modelworkermanager/modelworkermanager.go`). The activated
watcher documents that it does not report deletions, and its mapper
re-queries the activated `v_model` view, dropping IDs no longer present
(`domain/model/service/service.go` and
`domain/model/state/controller/state.go`). The terminal model lookup can
return `modelerrors.NotFound`; the retrying model-config lookup instead
reports the observed missing `model` table as a SQL error. This is a
plausible missed-terminal-event mechanism, not a confirmed event sequence
or a validated fix. Between the pinned revision and refreshed upstream
`a004fed2af`, the manager, activated watcher and model-config state
paths did not change; the model state file changed for an unrelated
connection-info query. The newer tip has not been run.

## Minimal reproduction follow-up (2026-12-09)

The user requested a human-oriented minimal reproducer, questioning whether
eight models and repeated status/config calls are necessary. The user also
prefers normal current-controller/current-model CLI flow in the issue rather
than `--no-switch` and unnecessary environment variables. The edited issue
draft is user-owned and must be preserved while integrating verified results.

The original positive controller remains running and untouched. At
20:25 UTC the host had about 40 GiB available memory, no sampled swap I/O,
and about 27.6 GiB free in the default LXD pool. Begin with a separate
three-controller stock cluster, one empty model and no workload or load
calls. Sample matching worker UUIDs after normal teardown for at least five
minutes; do not conclude the full issue is absent if this reduced case
does not reproduce. Retain any positive specimen.

The user subsequently explicitly requested teardown of the original
controller and a faster reproduction using the configured `lxd` cloud.
Before teardown, `stock41-dqlite-ha-repro` had the recorded UUID
`1f720659-1311-459e-8677-f3d38e5c7f86` and only its controller model;
its original samples and logs remain in the private session directory.
At 20:28 UTC normal `destroy-controller --no-prompt` completed; the
controller registration and all three original controller containers
were confirmed absent. No other controller was targeted. The configured
`lxd` cloud has APT and Snap proxy keys set; their values are private.

The replacement `stock41-dqlite-ha-minimal` controller UUID is
`6d5eb33f-fa17-4a32-86c1-dcb107a30b07`; controller containers are
`juju-c1d0f0-{0,1,2}`. All three units became active/idle and all three
members became voters by 20:36 UTC; the running agent binaries match the
pinned stock agent. APT and Snap proxy values were configured from controller
settings. One empty model, `minimal-empty`, UUID
`4b1b52c6-587f-4f84-83d6-82f2223976ee`, had a started model worker on
each node before its normal destruction at 20:36:31 UTC. No model machines,
applications or benchmark calls were created. At 20:36:42 UTC the model
was absent from inventory and the UUID was absent from all three worker
reports. A five-minute follow-up is pending; this is not yet a full
non-reproduction conclusion.

At 20:43:13 UTC (6 minutes 31 seconds after the first sample) the empty
model UUID remained absent from inventory and every model-worker-manager
report. The simplest empty-model trial did not reproduce the symptom;
this one attempt does not establish that load, machines or applications
are required. The next reduction adds one workload machine without charms
or benchmark calls.

The one-machine model `minimal-machine`, UUID
`c59cc68e-1c5e-4079-8215-aa7026e452cb`, had one started Ubuntu 22.04
container `juju-e452cb-0`, no applications and started model workers on
all three nodes. It was destroyed normally at 20:47:51 UTC. The first
post-destroy sample was delayed until 20:50:34 UTC: the model, workload
container and all three model workers were absent; no `no such table:
model` lines were found in the captured node logs. The controller units
were active/idle and members remained voters. A follow-up sample is pending.
At 20:56:07 UTC, 5 minutes 33 seconds after that sample, the deleted UUID
remained absent from all three model-worker-manager reports and inventory.
One one-machine attempt without charms or load did not reproduce the
symptom; its first post-destroy sample was delayed as noted above.

The user clarified that a full five-minute wait is not necessary for
minimization: the original positive had repeated errors seconds apart.
For a reduced positive, require a removed UUID to remain in a worker report
and a later sample showing its retry count increasing, without prescribing
a five-minute delay. A one-charm trial is currently being destroyed; its
unit was idle but its workload was in maintenance (`Started`), not active.
The one-unit charm's token did not converge without a relation. No
two-concurrent-model trial has yet been run.

The one-unit model `minimal-app`, UUID
`0f21b71f-08ab-44fa-8e1c-f29ee0ba6cd3`, had one started Ubuntu 22.04
container `juju-ba6cd3-0` and one `juju-qa-dummy-source` revision 6 unit.
The agent was idle, but the workload remained in maintenance with `Started`
because the charm had no sink relation; do not describe it as active or
token-converged. No load or status/config benchmark calls were made.
All three nodes had a started model worker before normal model destruction.
At 21:00:11 UTC the UUID and workload instance were absent, but machine 0
still had its model worker; its charm-revisioner was stopped without a
start count. At 21:01:11 the same worker remained with charm-revisioner
starting at count 5. At 21:02:26 it remained with count 11, while the
model stayed absent from inventory. Machine 0 logged repeated
`no such table: model` errors; the log lines do not identify the model UUID.
This is a positive reduced reproduction without a second model, relation,
load sweep or five-minute wait. Do not disturb the retained controller
unless the user authorizes it.

The user's issue draft was updated to describe this reduced case using the
normal current-controller/current-model flow, without `--no-switch` or
per-command environment variables. The trial actually used explicit
controller and model targets, so the human-oriented command sequence is
identified in the draft as not independently run end to end. No issue was
published and the planning changes remain uncommitted.

The issue draft was subsequently reorganized to match the current upstream
`.github/ISSUE_TEMPLATE/bug-report.yml` form. Its default labels are
`kind/bug` and `needs-triage`. Internal specimen and benchmark-history
details were removed; the reduced evidence, command-sequence limitation
and unconfirmed investigation hypothesis remain. Publication still requires
approval of the exact destination, title, body, labels and create action.

On 2026-12-10 UTC, a contrast trial on the same controller deployed the
same charm revision, base and token with `virt-type=container`, but let
`juju deploy` create the machine rather than adding one first. Model
`minimal-auto` UUID `46cb9b63-e217-4cf8-80d1-12dfea92c538` had a started
worker on all three controllers; its machine was started, its unit agent
idle, and its workload in maintenance. Normal destruction reported
`no such table: model` while polling model status, but the model and
container `juju-92c538-0` disappeared. The UUID was absent from all three
worker reports at 01:06:16 UTC and 01:07:20 UTC. The previous positive
UUID remained on controller 0 with charm-revisioner start-count 138 at the
second sample; all controller units were active/idle. This one negative
trial does not establish that explicitly adding the machine causes the
stale worker. The issue draft records the contrast without removing the
tested explicit-machine steps. The user approved the revised title, body,
destination and labels. Issue `juju/juju#24100` was created and its title,
labels and exact body were verified.

## Cleanup (2026-12-10)

The user requested cleanup and a planning progress commit. The original
`stock41-dqlite-ha-repro` controller was destroyed earlier, as recorded
above. `stock41-dqlite-ha-minimal` had only its controller model remaining
and was normally destroyed without force. At 01:37 UTC neither controller
registration nor their controller containers remained; the reduced-trial
workload containers were also absent. Other controllers were not modified.
Private reproduction reports remain in this session's `files/ha-repro/`.
