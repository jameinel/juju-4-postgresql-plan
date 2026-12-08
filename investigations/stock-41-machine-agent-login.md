# Machine-agent login during Juju 4.1 scale setup

## Result (2026-12-08)

**Not reproduced on stock 4.1 in one 16-model run.** All 16 machine
agents started, all 64 units converged, and all five load phases and
their token-settling checks passed. This is a negative result at the
tested revision, not evidence that the PoC introduced the bug. It
doesn't distinguish an intermittent upstream failure, an upstream
change since the PoC base, or a PoC-specific change. A matching positive
on stock would show that the PoC changes aren't necessary to produce the
symptom, but would still not prove the same internal cause.

Setup took 560.13 s with two workers. Machine readiness p50/p95 was
55.99/61.06 s. Each load phase ran 160 config calls and 160 status
calls without errors. Throughput excludes token settling:

| Clients (run order) | Load seconds | CLI ops/s | Config p50 ms | Status p50 ms |
|---:|---:|---:|---:|---:|
| 16 | 7.13 | 44.91 | 270.2 | 374.6 |
| 8 | 6.66 | 48.06 | 137.1 | 147.8 |
| 4 | 7.87 | 40.66 | 90.6 | 91.7 |
| 2 | 13.15 | 24.33 | 76.9 | 80.9 |
| 1 | 24.45 | 13.09 | 71.1 | 77.4 |

These are CLI timings from one run, not isolated dqlite measurements
or a matched comparison to PostgreSQL. At 16 clients, higher latency
coincided with slightly lower throughput than at eight; the fixed
phase order and lack of repeats preclude choosing an optimal client
count. Host samples show swap activity during setup (peak sampled
swap-out about 175 MiB/s); the controller guest showed no swapping.
The host pressure did not prevent successful provisioning in this run.

Normal serial teardown took 82.48 s. All 16 recorded model UUIDs and
their LXD workload instances were confirmed absent; no force was used.
`bench-stock-41` remains healthy with just its controller model. No
stock failure specimen exists. Both PoC controllers, `bench-pg-db`,
and the original failed dqlite specimen remain in place.

## What prompted the stock run

On 2026-12-08, the PoC dense benchmark completed at two and four models
on both backends. At eight planned models, PostgreSQL reached four ready
of six created models, and dqlite reached seven ready of eight. Both
stopped in setup, before timed load. All three affected Ubuntu 22.04 LXD
containers completed cloud-init and opened a WebSocket to the expected
controller and model, but the machine agent received:

```text
invalid entity name or password (unauthorized access)
connection permanently impossible
agent should be terminated
```

Juju reported the machine running with the agent `down`. Systemd showed
the enabled service inactive/dead with `ExecMainStatus=0`; its
`Restart=on-failure` policy did not restart a clean exit. No charms had
been deployed in the affected models. This is a login failure, not
evidence of a failed TCP connection, an OOM, a cache miss, or a confirmed
password race. See the [eight-model record][poc-eight] for timings and
cleanup.

## Stock configuration and reproduction

The stock client and running controller agent were clean 4.1-beta3
builds at `11bc591cad40ddbaba5e41cf28c0cdd2f4d517ce`, verified against
GitHub's `juju/juju` `4.1` branch on 2026-12-08. The running agent's
executable hash matched the local stock agent, and the VM held dqlite
Raft files. The PoC's upstream base,
`fe1be6951617f750ecb5dfb4877f18f6b34237cc`, is an ancestor of this build.
The PoC pilot binaries were built at
`51a23ec847`; the stack tip at the time was `c8dd46a41f`.

| Component | SHA-256 |
|---|---|
| Stock `$HOME/go/bin/juju` | `4f99d0ef422f969e069e79b4b258ac0553d8c1095879b9cf13d5310fde325b9f` |
| Stock running `jujuagentd` | `2385557d2c583a54c75c4563994c1ec3da478c621727041f8b38cd2d5f9ef554` |
| Controller charm rev 482 | `999e27a157d7f279fdf1b016ceb8e1d402c2f31297db333943494a2c259a10fd` |
| Cached controller VM image | `a80e9c9fd0d484dec024da3e9e264bbad4ce159b5312d6e149ef6ad532e18e43` |

Stock bootstrap took 100.491 s on a cached Ubuntu 24.04 LXD VM
(4 vCPU, 8 GiB RAM, 12 GiB root disk), matching the PoC controller VM
shape. The stock controller is `bench-stock-41`, UUID
`aa86d356-8d43-4fd3-8d26-ecc0f727ccaa`, VM `juju-e408e9-0`, controller
model UUID `cb3177b7-7e22-4fdc-8e20-552902e408e9`. Use the normal Juju
home, not a separate `JUJU_DATA`, and name the controller explicitly.
The host had 28 logical CPUs and about 61 GiB RAM. Both idle PoC
controller VMs, the database container, and the failed PoC specimen
remained present; no competing benchmark ran.

The workload used the cached Ubuntu 22.04 image and the same APT and
Snap Store proxy defaults as the retained PoC dqlite model. All 16
stock models inherited the five checked settings. These are
configuration controls, not evidence of cache hits. When checking
inheritance, `juju model-config --format json` uses capitalized `Value`
and `Source` fields. Do not copy proxy values into shared evidence.

From the planning checkout (harness Git blob
`71cc67d9201d377ff430d0fd9a4afa68963109c4`), with the stock controller
already bootstrapped and healthy, the workload command was:

```sh
timeout -s INT -k 20s 2400s env -u JUJU_DATA \
  python3 scripts/juju-scale.py run \
  --juju "$HOME/go/bin/juju" --controller bench-stock-41 \
  --case upstream --revision 11bc591cad40ddbaba5e41cf28c0cdd2f4d517ce \
  --layout dense --models 16 --sinks 3 --setup-workers 2 \
  --clients 16 8 4 2 1 --rounds 10 \
  --output-parent "$HOME/.local/share/juju-pg-poc/bench-stock-41-16-20261208"
```

Each setup worker creates a model, adds one LXD container, waits for its
agent, then colocates one `juju-qa-dummy-source` unit (rev 6) and three
`juju-qa-dummy-sink` units (rev 7), `latest/stable`. It checks that all
four units converge before taking the next model. The planned phases
each write 10 config/status pairs per model, with token settling outside
the throughput measurement. The harness defaults to 900 s readiness and
120 s command limits. See [the benchmark contract](../BENCHMARKS.md).

## Investigation handoff

1. Start with read-only comparison against a healthy machine. Correlate
   provisioner, `cloud-init`, and first agent-login timestamps by model
   UUID, machine UUID, and provider instance ID, not just `machine-0`.
   Check Juju agent status, `cloud-init status`, and `systemctl show
   jujuagentd-machine-0 -p ActiveState -p SubState -p Result
   -p ExecMainStatus`. Filter `/var/log/juju/machine-0.log` to the
   connection and terminal-error lines. Do not restart, re-provision,
   reset credentials, or destroy a retained specimen without approval.
2. At the pinned revision, trace `internal/worker/computeprovisioner`
   and `provisioner_adapters.go` from initial password persistence
   through instance configuration and the instance/nonce write. Compare
   that ordering with `internal/worker/apicaller/connect.go`:
   `connectFallback` tries the configured/current or old password and
   retries `NotProvisioned`; `ScaryConnect` treats final unauthorized
   as terminal and can rotate the password after a successful fallback.
   `apiserver/common/password.go` handles the password update.
3. Distinguish the controller's actual rejection branch.
   `apiserver/admin.go` returns a generic unauthorized message;
   `apiserver/authentication/agent.go` calls
   `MatchesMachinePasswordHashWithNonce`. The query in
   `domain/agentpassword/state/modelstate.go` matches UUID, password
   hash, and nonce before checking whether an instance ID exists.
   `NotProvisioned` and a credential/nonce mismatch are therefore
   different hypotheses. Verify model-service routing and whether
   rotation was reached. Record match booleans and event order, not
   plaintext, password hashes, nonces, raw `agent.conf`, or DB URLs.
4. With separate approval, reduce the workload to model creation and
   `add-machine` only; no charms are needed to exercise the observed
   failure point. Compare one versus two setup workers at the same
   model count, then exact stock base `fe1be69516` versus the newer stock
   revision under the same cache and host conditions. Record attempted,
   started, and terminally rejected machines, including clean runs.
   Do not infer a concurrency cause from one setup attempt.

The original retained specimen is
`bench-dqlite:scale-142f39d59f5b47de-3`, model UUID
`22112624-e1e7-4c96-8cd8-ef9d6b472543`, instance `juju-472543-0`. The
two failed PoC PostgreSQL models were removed after specific force
approval; their evidence remains in the private logs. No new cleanup
permission follows from that earlier approval. HA and a repeat-balanced
backend comparison are not part of this investigation.

Private evidence lives under `~/.local/share/juju-pg-poc/`:

| Directory | Evidence |
|---|---|
| `bench-eight-models-20261208/` | Both PoC attempts, status snapshots, sanitized failed-agent excerpts, resource samples and proxy inheritance checks |
| `bench-stock-41-16-20261208/` | Stock bootstrap, build provenance, run and cleanup logs, host/controller resource samples, and `verified-workload-proxies.jsonl`; `workload-defaults.json` is private |
| `bench-stock-41-16-20261208/juju-scale-abd_ricb/` | Stock run metadata, phase and operation timings (including teardown), model UUID receipts and status snapshots |

[poc-eight]: ../stages/09-bootstrap.md#eight-model-dense-attempt-2026-12-08
