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
- Head: `8a98da96aa33f58a0f9690fc3dacb98e5a1885a9`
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

Out of scope: peer-relation broadcast topology, application databag mode,
multi-token chains, a bundled harness.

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
