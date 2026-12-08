# Machine provisioner duplicate-start investigation

## Result (2026-12-08)

The retained PoC dqlite failure shows two provisioning attempts for the
same logical machine. The second started after the first was registered,
and failed because the LXD instance already existed. The shared provisioner
generates and stores a new password for each attempt before trying to start
the instance. This is a strong explanation for the first instance's later
unauthorized login: the second attempt can overwrite its password.

The duplicate start and terminal login failure are observed. The password
overwrite and exact rejection branch are inferred from the source and event
order, not directly measured. A deterministic reproduction and a safe
comparison of the retained agent's credential with the stored hash remain.
The relevant provisioner and authentication code is unchanged from the PoC
upstream base, so the race is not established as PoC-introduced. The PoC
could still affect its frequency.

## Retained specimen

The specimen is `bench-dqlite:scale-142f39d59f5b47de-3`, model
`22112624-e1e7-4c96-8cd8-ef9d6b472543`, instance `juju-472543-0`.
All times below are UTC on 2026-12-08; the model-scoped `juju debug-log`
displays local EST, five hours earlier. The model's log records:

| Time | Event |
|---|---|
| 16:18:30 | One provisioner task loop starts; machine 0 is pending. |
| 16:18:31 | The first attempt tries `StartInstance`. |
| 16:18:32 | Machine 0 is classified pending again. |
| 16:18:32 | The first attempt reports the machine started and registered. |
| 16:18:32 | A second attempt tries `StartInstance`; LXD says it already exists. |
| 16:19:22 | The agent connects with its old password and receives unauthorized; it exits. |
| 16:20:18 | The second attempt exhausts its instance-start retries. |

The machine remains `down` while its instance is `running`. Cloud-init
finished successfully, and systemd reports the agent inactive/dead with
`ExecMainStatus=0`. There is no successful login or password-change line in
the agent log. The healthy PoC controller agent is active and connected, but
is a bootstrap machine, not a matched workload-machine control.

The two removed PoC PostgreSQL specimens also show a successful provider
instance start followed immediately by repeated attempts to start the same
instance in the controller log: `juju-658ea6-0` at 16:00:50 and
`juju-c49134-0` at 16:03:15. Their model logs and credentials have not been
compared, so the same password mechanism is not established for them.
The earlier 16-model stock run succeeded; its workload machines were removed
and it does not exclude this intermittent failure.

## Source trace and candidate interleaving

These paths are in the Juju code repository. PoC binaries were built at
`51a23ec8474e40e2e4f7cef07a8da69766c508e7`, based on stock
`fe1be6951617f750ecb5dfb4877f18f6b34237cc`. The newer stock control was
`11bc591cad40ddbaba5e41cf28c0cdd2f4d517ce`. There is no diff between the
base and either tested revision in `internal/provisionertask`,
`internal/worker/computeprovisioner`, `apiserver/authentication/agent.go`,
or `domain/agentpassword/state/modelstate.go`. The initial nonce update in
`domain/machine/state/machine_cloud_instance.go` is also unchanged.

1. `internal/provisionertask/provisioner_task.go:367-393` classifies
   machines and later queues the resulting pending list. `pendingOrDead`
   holds a read lock while classifying but releases it before queueing.
2. The first worker completes instance registration, logs success, then
   removes the machine from `machinesStarting` under the lock
   (`provisioner_task.go:1412-1422`). If a second event classified it
   pending before registration and reaches the queue after that removal,
   `queueStartMachines` accepts the stale pending entry
   (`provisioner_task.go:1393-1401`). The timestamps are consistent with
   this interleaving, but do not independently prove the lock ordering.
3. Each `doStartMachine` calls `setupToStartMachine`, which calls
   `constructInstanceConfig`; that generates a fresh password and persists
   it before constructing the instance configuration
   (`provisioner_task.go:870-907`, `:1476-1527`, `:1650-1665`).
   `domain/agentpassword/state/modelstate.go:178-214` updates the existing
   machine's password hash unconditionally. The subsequent LXD
   already-exists retries reuse that attempt's configuration.
4. The first successful attempt sets its nonce and instance ID in a
   transaction (`domain/machine/state/machine_cloud_instance.go:161-205`,
   `:264-285`). A second password write can therefore leave the registered
   instance's original nonce paired with a different password hash.
   Authentication checks UUID, password hash and nonce together before
   testing the instance ID (`domain/agentpassword/state/modelstate.go:
   221-282`); a mismatch returns unauthorized, not `NotProvisioned`.
   `internal/worker/apicaller/connect.go:124-165,196-219` treats the
   final unauthorized response as terminal. Password rotation happens only
   after a successful connection.

There is a separate early-login window: the nonce is only persisted after
`StartInstance`, so a login before that transaction can also fail the nonce
match rather than receive `NotProvisioned`. For this specimen, first
registration was logged about 50 seconds before login; the duplicate
password overwrite is the stronger candidate.

## Next investigation steps

- Add a deterministic, barrier-controlled test in the provisioner suite:
  classify pending while the first start is in progress, pause before
  queueing, let the first registration finish and the starting flag clear,
  then resume. Assert whether a second attempt changes the persisted
  password and whether the first instance can still authenticate. Run at
  both the pinned stock base and PoC revision; no implementation or fix
  is approved by this investigation.
- If practical, compare the retained agent credential and nonce to the
  correct model's stored machine row using a read-only, local boolean-only
  check. Do not output or retain credentials, hashes, nonces, agent config
  or database URLs. The current row is later evidence, not a snapshot of
  the exact login instant. Confirm machine UUID and model routing.
- Compare healthy workload logs when a matched specimen is available, and
  inspect any preserved PostgreSQL model-scoped logs. A separate live
  workload, restarts, credential reset, reprovisioning or specimen cleanup
  requires approval as described in
  [the stock login handoff](stock-41-machine-agent-login.md).

No specimen, controller configuration, code checkout or published artifact
was modified. This record is a local, uncommitted investigation handoff.
