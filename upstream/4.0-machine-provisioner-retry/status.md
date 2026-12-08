# Machine provisioner duplicate start

## Current state — 2026-12-08 20:07 UTC

- Owner: session `7d23d956-96b9-4830-9089-2e51488b8f88` (user-directed).
- Branch: `4.0-machine-provisioner-retry`, worktree
  `.worktrees/4.0-machine-provisioner-retry`.
- Base: `upstream/4.0` at `8118c8934a7427b3155293f4a4fcd1b3028924e3`.
- Head: `ebd7369a1a0ec513b0e6a09f3be93be94b00c087`
  (`fix(provisioner): skip pending machines already being started`),
  pushed to `origin/4.0-machine-provisioner-retry`.
- PR: https://github.com/juju/juju/pull/24084 (open, not draft), base
  `juju/juju:4.0`. Published with user approval on 2026-12-08; title, base,
  head and body verified against [pr.md](pr.md).
- Next: monitor CI and reviews; run the live LXD functional QA. The fix
  merges forward into 4.1. Hand the landing to the coordinator for the
  shared summaries.

## Decisions

- 2026-12-08: The first fix (`891dfd173a`, superseded) re-read the
  instance ID at the start of `doStartMachine`. The user judged it a
  symptom guard. Approved replacement: fix the check order in
  `pendingOrDead` by skipping Pending machines whose `machinesStarting` flag
  is set, under the classification RLock. Do not keep the re-check as an
  extra defense.

## Scope

Stock-upstream provisioner bug found while investigating a PoC scale-test
failure ([investigation](../../investigations/machine-provisioner-retry.md)).
Not a SQL/schema task; the root-cause SQL contract does not apply.

- Paths: `internal/provisionertask/provisioner_task.go`,
  `provisioner_task_test.go`, `export_test.go`.
- Prerequisites: none.
- Approved behavior: `pendingOrDead` does not return a Pending machine
  whose `machinesStarting` flag is set. It checks the flag under the same
  RLock as classification. Workers clear the flag under the write lock only
  after `SetInstanceInfo`, and only the main loop queues starts. So either
  the machine is still starting, or the instance ID read sees its
  registration. Dead classification of starting machines is unchanged
  (deferred stop).
- Acceptance: a deterministic regression test that fails without the fix
  (two StartInstance calls, changed password) and passes with it; affected
  provisioner packages pass with `-race`; stress shows no flakes.

## Root cause

`processMachines` classifies a machine as pending from `InstanceId`
(NotProvisioned) under an RLock, releases it, then `queueStartMachines`
makes distribution-group, provisioning-info and model-config API calls
before checking `machinesStarting`. The in-flight start registers the
instance (`SetInstanceInfo`) and only then clears `machinesStarting`. If
that happens inside the window, the stale pending entry is queued.
`setupToStartMachine` → `constructInstanceConfig` generates a password and
calls `SetPassword` before StartInstance, so the running agent later gets
unauthorized. On LXD the second StartInstance fails with "already exists";
providers with unique instance names would leak a duplicate instance.

Triggers require a second machine-watcher event while the first start is
in flight (the watcher fires on insert, life change, delete and
reprovision, not on password or nonce updates) plus completion inside the
API-call window; API latency under load widens it. Concurrency limits are
not required. The exact source of the duplicate event in the specimen is
unverified; a likely candidate is a machine added at provisioner startup
appearing in both the initial query and an insert change.

The 4.0 and 4.1 provisioner-task logic is the same for this path (4.1 adds
only nonce-format, Loki and tracing changes). Not checked on 3.6.

## Evidence

- Reproduction (buggy-behavior assertion) on PoC base `pg-poc/09-bootstrap`
  and on `upstream/4.1` `db1558f409`: passed, 812 stress runs, 0 failures.
  Retained on scratch branch `repro/machine-provisioner-retry`
  (`.worktrees/repro-machine-provisioner-retry`): repro `95d25a7a79`, then
  `ec0d72a6ac`, which carries the ordering fix and the current test. Its
  commit message is stale from the superseded fix. Not for PR.
- Regression test `TestStalePendingDoesNotStartRegisteredMachineAgain`
  forces the interleaving. A one-shot `testMachine` InstanceId hook lets
  the first start register its instance during the second event's
  classification lookup, then returns stale "not provisioned". Later
  distribution-group lookups wait for the worker pool to become idle.
  Unmodified upstream `provisioner_task.go` on 4.0 and 4.1: fails
  (`startCalls` 2, password changed).
- With the ordering fix, on 4.0 at `ebd7369a1a` (and 4.1 at `ec0d72a6ac`):
  - `go test -race -count=1 -timeout 300s ./internal/provisionertask/
    ./internal/worker/computeprovisioner/...
    ./internal/worker/containerprovisioner/...`: pass on both.
  - 4.0: `go test -race -c` + `timeout 61 stress -timeout 30s ...
    -test.run 'TestProvisionerTaskSuite/TestStalePendingDoesNotStartRegisteredMachineAgain'`:
    812 runs, 0 failures.
  - 4.0: `golangci-lint run -c .golangci.yml
    ./internal/provisionertask/...`: 0 issues; `txncheck "$PWD"`: pass.
  - `gci` applied to touched files.
- Not run: live LXD functional QA, `STATIC_ANALYSIS=1 make pre-check`,
  stress and lint on 4.1, real-dqlite tests (not applicable; no database
  code changed), 3.6.
