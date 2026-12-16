# dummy-load test charm for bounded hook load

## Current state

- Owner/session: `fb3f3783-02df-4eda-b407-59f007c5366c` (user-directed
  breakout from the [BENCHMARKS.md](../../BENCHMARKS.md#deferred-bounded-hook-feedback-workload)
  deferred hook-feedback workload, 2026-12-15).
- State: implemented, validated live, pushed and published to Charmhub
  edge. PR deliberately deferred while the user uses the charm in load
  testing.
- Branch: `4.1-dummy-load-charm` on `jameinel/juju`; worktree:
  `.worktrees/juju-qa-benchmark-load-operator` (directory keeps its
  original name; branch was renamed).
- Base: `a70eb8a7c27253eb780b90352b31ebae881c977a` (upstream 4.1, verified
  as the 4.1 tip on 2026-12-15).
- Local head: `19040dc23d2a81470357ec967ae26eac96e02dd5`
  `feat(testcharms): add scheduled dummy-load runs`, not pushed.
- Published head: `8a98da96aa33f58a0f9690fc3dacb98e5a1885a9`
  `feat(testcharms): add dummy-load charm for bounded hook load`, pushed
  to `origin/4.1-dummy-load-charm`.
- Charmhub: `juju-qa-dummy-load`, registered by `jameinel`. Revisions on
  `latest/edge` (2026-12-15): 1 amd64, 2 arm64, 3 s390x, all ubuntu 24.04.
  Nothing on stable yet.
- PR: none. Target when ready: `juju/juju` `4.1`.
- Blockers: none.
- Next:
  - Use the charm in load testing; fold any fixes into the branch.
  - Prepare `pr.md` (prospective merge message with QA steps) and obtain
    approval before opening the PR.
  - Decide Charmhub ownership: invite the Juju team as collaborators, or
    have Juju Release Engineering publish it like the other `juju-qa-*`
    charms. Promote revisions to `latest/stable` once edge is proven.

## Scope and agreement

Add `testcharms/charms/dummy-load`, a machine charm that generates
regular, bounded hook traffic between applications for Juju load and hook
latency testing. One cohesive tool, not a general load framework. No
harness ships with it; benchmark scripts drive it with `juju run`.

Approved behavior (decided with the user, 2026-12-15):

- Implementation: a single bash `dispatch` plus stdlib `report.py`, no
  ops/Python dependencies. Readability before performance.
- Location: in-tree beside dummy-source/sink; published as
  `juju-qa-dummy-load` so 3.6 users get it from Charmhub.
- Topology: `out` (provides) and `in` (requires) endpoints, interface
  `dummy-load`; wire ping-pong or rings explicitly. Single-unit
  applications intended; one token per chain (scale with more chains).
- Transport (`transport` config): `relation` (unit databag
  `relation-set`) or `secret` (unit-owned secret per `out` relation,
  `secret-set` per step, obsolete revisions pruned). Units accept both.
- Rate: `delay` and `jitter` in seconds (any size); `payload-bytes`
  padding; `status-updates` edges (default) or steps.
- Actions: `begin` (steps, timeout, run), `halt`, `report`. Names avoid
  `start`/`stop` hook collisions.
- One active run at a time: `begin` refuses while the unit's last run is
  active; the user must `halt` first. No `force`.
- Completion wave: the unit receiving 0 marks the run complete and
  forwards 0 once, undelayed, so every unit shows complete.
- Strict deadline: nothing is forwarded after `begin` time plus `timeout`.
  Expiry is not messaged; each unit marks the run expired from a late step
  or its `update-status` hook. `report` returns the immediate `state`.
- Halting a whole ring is scripted per unit; no halt broadcast, to keep
  the run lifetime predictable.

Out of scope for the standalone workload: peer-relation broadcast
topology, application databags for steps, multi-token chains, a bundled
harness.

## Fleet coordination design (2026-12-16)

Worker actions implemented locally; the coordinator charm and control
relation are still proposed. Revised after review the same day.
Run a fleet with `juju run` against one coordinator (`begin`, `report`,
`collect`, `halt`), without the planning harness for workload results.
Controller and host metrics (RPC rates, CPU, pressure) still need an
external collector; `begin` returns the absolute window bounds for it.

Prototype assumptions:

- The coordinator and every worker run matching revisions. The control
  protocol and step format may change without compatibility shims or
  version fields.
- Clocks agree across units, as hop latency already assumes.
- Idle background from unselected units, such as `update-status` at the
  default 5-minute interval, is well below the generated load. It is not
  reported.

### Topology

- **Separate coordinator charm.** Add it beside dummy-load in
  `testcharms/charms/`; dummy-load gains only the worker side of an
  opt-in `control` relation. Juju has no per-role action sets, so one
  charm would give coordinator and worker `begin` the same name with
  different parameters. A role chosen by config can change at runtime,
  and a charm that both provides and requires the control interface can
  be wired worker to worker. The coordinator only aggregates, off the
  hot path, so it can use Python while `dispatch` stays one bash `case`
  statement. Cost: a second Charmhub charm to register and release.
  `juju run` targets one application at a time
  (`cmd/juju/action/run.go:149`), so fleet-wide control needs the
  coordinator.
- **Relate both units of every ring** to the coordinator's offered
  endpoint. Cross-model relations show placeholder names, so each worker
  publishes its identity on the control relation: model UUID
  (`JUJU_MODEL_UUID`), application and unit, and its `in`/`out`
  neighbors. The coordinator rebuilds rings from the neighbors, picks
  one seed per ring, and selects rings by count and placement (spread
  or concentrated).
- **Co-locate each pair; spread rings** across machines and models.
  Manual and coordinated runs on one ring share the one-active-run
  guard, so they cannot overlap.

### Start with a slow warm-up

- **One broadcast.** `begin` freezes the selected rings and expected
  reporters, then writes the schedule to the selected rings' control
  relations in one action. Unselected units get no control hooks. Juju
  4.1 commits an action's writes in one transaction
  (`domain/unitstate/state/commithook.go:25-35`); cross-model delivery
  and receiver hooks remain asynchronous.
- **Schedule contents:** run ID, ramp time R, warm-up delay, window
  bounds and stop time. Each seed begins in the hook that delivers the
  schedule. A schedule that arrives after R is a miss, not a late join.
- **Pace instead of a timer.** Every unit forwards with the warm-up
  delay before R and the configured delay after it, so the ring keeps
  each unit busy and no timer is needed. The step carries R and the
  warm-up delay, so the partner applies the same pace. Units switch up
  to one warm-up delay plus hop latency apart; the warm-up after R
  (default 30 seconds) must exceed that. Scale the warm-up delay with
  ring count: 32 rings at 10 seconds is about 3 hops/s, below the
  9–10 hops/s [HA dqlite plateau][ha-sweep].
- **The delay holds the machine lock.** It is a `sleep` inside the hook:
  control hooks on that machine wait up to one delay, and rings sharing
  a machine would serialize.
- **No control writes** at R, at the window bounds or per hop. No
  acknowledgments before the window; reports establish readiness
  afterwards.
- **Rejected:** a host timer (`systemd-run` plus `juju-exec`) for a sharp
  kickoff. It adds root timers, accuracy tuning and cleanup, and only
  burst tests need it. `secret-expired` as a timer: the controller fires
  it, so the measured load delays it.

### Stop by schedule; end by run ID

- **Stop time as the step deadline,** a few seconds after the window
  ends. A unit records reaching it as `stopped`, distinct from `expired`
  for a manual run's timeout. A per-unit cap on run length bounds any
  schedule.
- **Recheck the deadline after the delay.** Both manual and scheduled
  runs check again after sleeping before forwarding a step.
- **One end record.** `halt` and `collect` publish the run ID, reason and
  window bounds. A worker that sees it stops forwarding that run if still
  active and publishes its summary once. `halt` before the window ends
  makes the trial incomplete. After the window, `collect` wakes rings
  that stalled or never started; running rings publish on their first
  step after the stop time without waiting for it.
- **Desired state keyed by run ID.** Delayed or duplicate control
  updates must not restart an ended run or end a newer one.
  `control-relation-broken` ends a coordinated run at that worker.
- **Rejected: a renewal-based dead man's switch** for measured trials.
  Each renewal costs a hook on every selected worker plus cross-model
  updates inside the window. Renewals delayed by saturation would stop
  rings falsely, where the data matters most. It also needs a live
  renewer, which brings back an external harness. A fixed stop time is a
  single-grant lease: for 30 + 60 seconds it bounds runaway load to about
  95 seconds. Extension may suit a future opt-in soak mode with
  infrequent, recorded renewals.

### Report incrementally from hooks

- **Worker summary.** Each worker publishes a complete summary for the
  run in its unit data on the control relation: schedule receipt time,
  first slow and first fast hop, first and last in-window activity,
  counts, how and when the run ended, a fixed-bucket latency histogram,
  and provenance (`JUJU_VERSION`, the charm URL in `.juju-charm`,
  config). Juju may coalesce changes, so the coordinator sees only the
  latest summary.
- **Coordinator hooks do the merging.** Each `control-relation-changed`
  hook reads that unit's data, which the hook has refreshed, and
  replaces that reporter's entry in a local file. It then updates the
  totals and its status, for example `run <id>: 14/16 reported`. Merge
  histogram buckets; do not average unit percentiles.
- **`report` returns immediately.** It reads only that file and returns
  `complete`, the reported and missing reporters, and results so far.
  It cannot wait: the unit agent runs one hook or action at a time
  under the machine lock (`internal/worker/uniter/operation/executor.go:125-127`),
  so report hooks queue behind it. An action's writes also commit only
  when it finishes (`internal/worker/uniter/runner/runner.go:311-355`).
  Operators poll `report` or watch the coordinator's status.
- **Validity.** Missing reports, misses, early stops, and rings not in
  fast mode before the window make a trial incomplete. `begin` refuses
  while the previous run is still collecting; `halt` ends collection and
  records the missing reporters. This keeps the coordinator's report
  hooks, one per selected unit, out of the next window.
- **Raw logs stay local** for operator retrieval; no charm-to-charm file
  copies or SSH keys.
- **Hold the control topology fixed** across compared arms; its standing
  cross-model relations are part of the system under test.

### Order

1. **Implemented locally at `19040dc23d`.** Worker `begin` accepts a
   slow warm-up and absolute stop time. `report` supports an explicit
   measurement window and returns observed timing even without one.
   The latest first normal-pace send and earliest last normal-pace send
   across selected units bound a candidate shared window. Missing timing
   or non-overlap means no common window is supported; check hop counts
   separately for stalls. A Juju 3.6.29 smoke test verified the ramp,
   windowed results from both units, and no forwarding after a manual
   deadline crossed during a delay. Fixture tests verified the timing
   fields in default and windowed reports.
2. **Proposed.** The coordinator charm and the `control` relation.

### Evidence

In two single-controller dqlite trials with 32 rings across **four
models**, first sends spanned 5.50 and 6.18 seconds; first partner receipts
spanned 5.83 and 6.60 seconds. Both trials had all selected rings running
before the measured window. The [HA 20-ring attempt][ha-sweep] timed out
before measurement; a slow warm-up may reduce startup interference, but
does not establish the timeout's cause or make that attempt valid.

[ha-sweep]: ../../benchmarks/README.md#dqlite-ha-dummy-load-sweep-2026-12-16

## Platforms

`build-for: [all]` packs, deploys and runs on 4.1.0.4 but Juju 3.6.31
rejects it: `manifest: architecture "all" not valid` (charm/v12
`Base.Validate` uses `arch.IsSupportedArch`). `charmcraft remote-build`
requires the charm directory to be a git root. Each of amd64, arm64 and
s390x therefore lists all three as `build-on`, so one `charmcraft pack` on
any of them produces all three charms. Possible Juju 3.6 issue: charmcraft
documents `build-for: [all]` for architecture-independent charms.

## Validation evidence (2026-12-15)

- `shellcheck dispatch` clean; `charmcraft pack` produces three charms with
  identical `dispatch` and per-arch manifests.
- Fake hook-tool simulation (session files, not retained): ping-pong,
  3-ring, steps=1, mixed transports, payload, begin refusal,
  halt-then-begin, expiry via `update-status` without duplicate events.
- Juju 3.6.29 (`lxd36-pgtest`, model since destroyed): relation hop about
  300 ms, secret hop about 330–580 ms with revisions pruned; completion
  wave on every unit; begin refusal; halt then begin; expiry status on a
  3-ring with `update-status-hook-interval=1m`.
- Juju 4.1.0.4 (`dqlite-ha-zfs-matched`, model since destroyed): 3-ring
  with a secret hop; 60-step run complete everywhere with pruning; begin
  refusal; halt on all units; expiry on all units; `payload-bytes=100000`
  observed in relation data. Hops averaged about 470–630 ms on a 3-node
  controller that also hosted other scale models (not a matched
  comparison with 3.6).
- Not verified: the secret payload contents; deploying the arm64 and
  s390x charms; Charmhub deploys on 3.6.

## Observations

- The Juju 4.1 client has no `juju wait-for`; the README does not use it.
- `charmcraft upload` gives up polling after a fixed 60 s
  (`POLL_DELAYS`); the first uploads still became approved revisions.
- Secret hops on 3.6 differed by direction (a ≈ 580 ms, b ≈ 330 ms).
  Unconfirmed hypothesis: the owner's `secret-remove` hooks queue ahead of
  `secret-changed`.
