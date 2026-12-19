# Controller departure hook and config-change socket

## Result (2026-12-19)

Removing one controller unit from a disposable three-voter cluster left
another unit's `dbcluster-relation-departed` hook failing because its local
config-change socket refused connections. Restarting that machine's agent
allowed the hook to complete, but the removed machine was still listed as a
Raft voter afterward. The cause of the refused connections and their
relationship, if any, to the stale membership are unknown.

The controller was running the **unpatched control** dqlite build, not the
follower-apply patch. This observation does not establish a regression in
stock Juju or implicate the patch.

## Environment and observations

All times are UTC on 2026-12-19. Juju was at
`ef513572b1ccde46818971edbb5fecf06902232e`, with agent version `4.1.1.1`.
The controller charm was revision 482 on `4.1/stable`. The control's
dqlite was `15a911c0c43cff9cf6c915d292243e08c3eeef95`, four commits after
the pinned `v1.18.8`, built statically with the copied musl toolchain; its
agent SHA-256 was
`de39fd833f4307f4bfd993b244fe698db36b82a15dbf93399203083a11bd178c`.
See the [benchmark record](../BENCHMARKS.md) for build and workload details.

The disposable LXD controller was `follower-apply-ha-rebuild-20261218`,
UUID `bc55172e-e2e4-4aed-8c8f-8aca9a69a6eb`; its controller model was
`cd2c6423-3d0d-4287-825c-7c10ffe59ec9`. It had three verified voters and
a four-model, 32-ring dummy-load fleet. After the HA trials, the control
agent was restored and `controller/2` was removed with the normal
`juju remove-unit controller/2 --no-prompt` operation.

| Time | Observation |
|---|---|
| 14:21:21 | `controller/0` first logged a failed `dbcluster-relation-departed` hook. Its charm attempted `GET /agent-id` through `/var/lib/juju/configchange.socket` and received `Connection refused`. Retries continued to fail. |
| Before 14:24 | The removed unit and machine 2 disappeared from Juju status, while `.describe-cluster` still listed `10.12.45.132:17666` as a voter alongside machines 0 and 1. |
| 14:24:38 | Machine 0's `jujuagentd-machine-0` service was restarted after capturing the failure logs. |
| 14:24:55 | The uniter retried and successfully ran `dbcluster-relation-departed`. Its log showed the charm writing a DB cluster containing units 0 and 1. |
| 14:25 | Both remaining units reported `active`/`idle`; `.describe-cluster` still listed the removed machine as a voter. |

Two live voters out of the three listed retain quorum at the observed time;
losing either would leave fewer than a majority. Unit status and the charm's
two-member configuration do not establish that Raft membership was changed.
No further controller was removed and no same-fleet one-voter benchmark was
run in this state. The disposable controller and its workload models were
subsequently destroyed during benchmark cleanup on 2026-12-19.

Private evidence is in the benchmark worktree's ignored
`_deps/follower-apply-benchmark/` directory:

- `rebuild-ha-departed-unit-0.log` and `rebuild-ha-departed-machine-0.log`:
  snapshots before restart.
- `rebuild-ha-departed-unit-0-after-restart.log` and
  `rebuild-ha-departed-machine-0-after-restart.log`: snapshots after the
  hook succeeded.
- `rebuild-ha-departed-unit-1.log`: surviving peer's unit log.

These logs contain environment details and must be reviewed before sharing.

## Follow-up

1. Reproduce on a fresh disposable controller with the stock Juju/dqlite
   build: establish three actual Raft voters, remove one controller unit
   normally, and capture status, unit and machine logs, and Raft membership
   before and after each transition. Repeat if necessary; do not assume the
   benchmark workload or custom control build is required.
2. Trace the lifetime of the controller-agent config worker and its listener
   in `internal/worker/controlleragentconfig/worker.go` and
   `internal/socketlistener/`. Determine whether the listener stopped,
   failed to start, or was replaced while the socket path remained. Capture
   worker state and socket connectivity before any restart.
3. Check removal ordering and retry behavior: when the departing machine is
   destroyed, when the hook updates the controller configuration, and which
   worker is responsible for removing a Raft member. Compare a successful
   hook retry with actual `.describe-cluster` membership over time.
4. Determine whether stale membership also occurs without the socket failure
   and whether normal retry eventually repairs it. Avoid forcing a second
   departure while two live voters are needed for quorum.
