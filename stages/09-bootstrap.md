# Stage 09: functional single controller and first comparison

## On 4.2

Branch `pg-poc-4.2/09-bootstrap` at `0361fde892`, two commits on
`pg-poc-4.2/08-dbaccessor`. They set the client, agent and snap versions to
`4.2-beta99` so PoC builds are easy to recognize. The first commit
(`90f89f0c7c`) was pushed on 2026-12-29 and the second on 2026-12-30. The
second fixes the snap versions, which the first left at `4.2-beta1`, so
bootstrap refused the snap.

**Bootstrap and the scoped D54 scenario passed on both backends on
2026-12-30**, at `0361fde892`. Benchmarks have not been run on 4.2; the
results further down apply to their recorded 4.1 revisions.

### Results, 2026-12-30

Both controllers used the same snap, client and agent, on LXD with Ubuntu
24.04 and controller charm revision 496 from `4.2/stable`.

| Check | PostgreSQL | dqlite |
|---|---|---|
| Bootstrap | Passed, about 1 minute | Passed, about 1 minute |
| Backend in `runtime.conf` | `postgresql` | `dqlite`, no `db-url` |
| Where the data is | `juju_controller` (101 tables, 20 views, 90 triggers) and the controller model's schema (264 tables, 60 views, 318 triggers); no dqlite files on the machine | Raft files in `/var/snap/jujud/x1/dqlite`; no PostgreSQL connections |
| Cross-model token on both sinks | Passed | Passed |
| Secret rotation, peek and refresh, tracked per unit | Passed | Passed |
| Restart of `jujud` and the machine agent | Same schemas and table counts; mixed secret revisions kept | Mixed secret revisions kept |
| Suspend, resume and revoke secret access | Passed | Passed |
| Unforced teardown of both models | Schemas went from four to three to two | `namespace_list` ended with only the controller model |
| Errors in the controller logs | Only connection errors from the restart | The same |

One dqlite workload machine stalled in APT for about five minutes: the shared
cache logged the `InRelease` error
[seen on 4.1](#fixed-build-dense-scale-rerun-2026-12-08). It happened again on
PostgreSQL in the repeat run below. Sending SIGHUP to the machine's two stuck
APT helpers (`/usr/lib/apt/methods/http`, in `CLOSE-WAIT` to the cache)
cleared it both times. Neither Juju nor the backend was involved, but the
setup times cannot be compared.

These runs used a session copy of the scenario script. The retained
[`scripts/d54.sh`](../scripts/README.md#d54-scenario) then passed all its
phases on a second, freshly bootstrapped PostgreSQL controller from the same
build. Afterwards the cleanup steps below left only `login_hook` and `public`
in the database.

Found along the way:

- **`destroy-controller` leaves two schemas behind** on PostgreSQL:
  `juju_controller` and the controller model's schema. The next bootstrap on
  that database refuses to start until they are dropped. dqlite has no
  equivalent problem, because its files go with the machine. See
  [controller teardown](11-future-work.md#11-controller-teardown).
- **`jujud.db-repl` hangs on a PostgreSQL controller.** It printed its banner
  and had not answered a query after 60 seconds. The REPL is out of scope,
  but it should refuse clearly.

Not covered: migration into PostgreSQL, cross-controller relations, more than
one controller, and any performance comparison.

### Bootstrap steps

The PostgreSQL server must have no `juju_*` schemas, and no test sweep may
run while a controller uses it. From the PoC worktree:

```bash
export POC=~/.local/share/juju-pg-poc-4.2
export JUJU_DATA=$POC/data JUJU=$POC/bin/juju
mkdir -p "$POC/bin" "$JUJU_DATA/lxd"
GOBIN=$POC/bin make jujud-snap-build
GOBIN=$POC/bin make juju jujuagentd jujuc
cp -p ~/.local/share/juju/lxd/client.{crt,key} "$JUJU_DATA/lxd/"
```

The separate `GOBIN` and `JUJU_DATA` keep the installed client and its
controllers out of the way. The copied files are the client certificate LXD
already trusts. Without them Juju generates another one, LXD rejects it as a
duplicate `juju`, and bootstrap reports no credentials.

Bootstrap on PostgreSQL. `bootstrap.yaml` (mode 0600) holds `db-backend`,
`db-url` and the APT proxy. For dqlite, omit that `--config` option and
change the name. Avoid `--debug`, which may log the URL.

```bash
$JUJU bootstrap localhost pgpoc42-pg \
  --config ~/.config/juju-pg-poc/bootstrap.yaml \
  --config bootstrap-timeout=900 \
  --controller-snap-path "$PWD/_build/snap/jujud_4.2-beta99_amd64.snap" \
  --no-switch
```

Run the scenario with [`scripts/d54.sh`](../scripts/README.md#d54-scenario)
from the planning repository, then clean up:

```bash
$JUJU show-controller pgpoc42-pg | grep controller-uuid
$JUJU destroy-controller pgpoc42-pg --no-prompt
scripts/postgresql-poc/drop-juju-schemas.py --controller <controller-uuid>
```

## On 4.1 (historical)

Branch `pg-poc/09-bootstrap`, on `pg-poc/08-dbaccessor`.
The [16-model repeated sweep](#sixteen-model-repeated-sweep-2026-12-09)
completed five trials per client level on each backend. PostgreSQL
led at 8 and 16 concurrent clients; dqlite led at 1, 2, and 4.
The [fixed-build scale rerun](#fixed-build-dense-scale-rerun-2026-12-08)
completed at 1, 2, 4, and 8 models on the replacement `bench-dqlite`
and `bench-pg` controllers. It did not reproduce the agent login
failure, but several dqlite setups stalled in APT before agent start.
The [eight-model attempt](#eight-model-dense-attempt-2026-12-08) stopped
before load testing on both PoC backends: newly provisioned machine
agents failed login. Its retained dqlite specimen was later removed with
approval when replacing the controller; diagnostic artifacts remain.
The [stock 4.1 follow-up](#stock-41-sixteen-model-dense-run-2026-12-08)
passed at 16 models; it did not reproduce the failure or determine
whether the PoC introduced it.
The [two-model pilot](#dense-scale-pilot-2026-12-08) and
[four-model follow-up](#four-model-dense-pilot-2026-12-08) passed on both
PoC backends on 2026-12-08. The repeat-balanced comparison and HA have
not run.

PostgreSQL bootstrap smoke passed at `09=51a23ec847` on 2026-12-05;
see [smoke result](#postgresql-bootstrap-smoke-2026-12-05). This does
not replace the full D54 functional scenario.
Current status (2026-11-19): [run 6](#run-6-approved-remainder-of-d54-2026-11-18)
passed scoped D54 correctness on PostgreSQL and real dqlite at
`a1a9610167`, including normal model teardown and namespace isolation.
Approved disposable cleanup is complete. Performance was not measured.

Approved scope (2026-11-18): the user made the consumer-token mismatch
nonblocking while its upstream design is investigated separately, and
approved [run 6](#run-6-approved-remainder-of-d54-2026-11-18) on fresh
disposable PostgreSQL/dqlite controllers, including disposable-resource
cleanup. Persistence, multi-unit secrets, restart, normal model teardown
and schema isolation remain gates. Old controller schemas are not cleanup
targets. Performance comparison is not part of this approval.

Historical status: 09-functional started 2026-10-28 (scenario fixed in D54). Run 1
failed on U15/U16 (integrated). Runs 2 and 3 (2026-11-05) each found a
PostgreSQL-only query defect on the login and uniter paths (fixed on
Stage 5). Run 4 at `09=75223c9543` created the PostgreSQL schemas but
was blocked by the Charmhub outage. Its instance and schemas have been
cleaned up with user approval. Run 5 at `09=f3340c6710` successfully
bootstrapped `pgpoc-pg`, verified PostgreSQL persistence and reopened the
same namespaces after restarting the controller agent. D54's PostgreSQL
workload, multi-unit secrets and restart checks passed. The same-revision
dqlite secret/restart checks and mixed CMR checks in both directions also
passed, but the original dqlite consumer's
`dummy-sink/1` remained idle with "Waiting for token" at the final snapshot.
The complete dqlite workload was therefore not verified healthy. Direct
database inspection found the token present and both sinks recording the
current settings version, despite unit 1's last hook reading an empty token.
Source inspection
identified a hash-reuse (ABA) timing window consistent with that mismatch;
the exact historical event ordering remains unconfirmed. The user subsequently
destroyed both PoC controllers. Read-only PostgreSQL validation on
2026-11-12 found all four workload schemas removed, but the controller and
controller-model schemas still present. No manual cleanup was performed.
See [post-destroy validation](#post-destroy-postgresql-validation-2026-11-12-utc).
The token investigation remains separate from the approved run-6 evaluation.
See the run log below. Read D38–D40 and [BENCHMARKS.md](../BENCHMARKS.md).

## Sixteen-model repeated sweep (2026-12-09)

Reused the verified `25819a65ce` agent and the same two single
controllers, with the original APT and Snap proxy defaults. Ran
PostgreSQL first. Its workload was removed and its model schemas
reclaimed before starting dqlite. Each backend provisioned 16 models
once, with one Jammy container and four dense-layout units per model.

Each sweep timed 30 config/status pairs per model at each client level
(960 CLI calls per timed phase). Five sweeps rotated the `16 8 4 2 1`
client order and paused 60 s between sweeps. All 25 load phases and
settling checks passed on each backend. Throughput excludes setup,
settling, pauses, and teardown. Standard deviation is the sample
standard deviation over the five phase throughputs per client level.

| Clients | dqlite mean ± SD (CLI ops/s) | PostgreSQL mean ± SD (CLI ops/s) | dqlite vs. PostgreSQL |
|---:|---:|---:|---:|
| 1 | 13.76 ± 0.67 | 10.09 ± 0.32 | +36.4% |
| 2 | 25.91 ± 4.82 | 20.63 ± 1.07 | +25.6% |
| 4 | 45.96 ± 2.88 | 36.41 ± 1.96 | +26.3% |
| 8 | 51.96 ± 9.91 | 59.00 ± 5.07 | -11.9% |
| 16 | 47.18 ± 9.27 | 65.36 ± 17.30 | -27.8% |

PostgreSQL's first 16-client sample was 35.12 ops/s; the other four
were 69.03–78.20 ops/s. The first sample is included, not discarded as
warm-up. This is variation within one deployment per backend, not
across boots. Backend order was not repeated, and the workload mixes
writes and client reads, so it does not isolate either capacity or
establish an HA result.

Host `vmstat` samples (five-second intervals, whole host) showed:

| Backend | Peak CPU in timed load | Lowest raw free RAM, whole run | Peak setup swap-out |
|---|---:|---:|---:|
| PostgreSQL | 68% | 5.79 GiB | 0.07 MiB/s |
| dqlite | 31% | 15.13 GiB | 33.74 MiB/s |

No swap-out was reported in sampled timed load on either backend, but
the host already held about 7.6–8.0 GiB in swap. The samples do not
record `MemAvailable` or per-instance peak RSS. Raw free RAM excludes
reclaimable cache and is not the memory budget for additional HA nodes.

PostgreSQL setup and normal teardown took 598.48 s and 61.07 s.
dqlite took 1017.01 s and 83.37 s. The dqlite setup includes an APT
stall on `juju-4b9846-0`: the cache logged the same Jammy `InRelease`
error, and the guest's HTTP workers were in `CLOSE-WAIT`. With user
approval, SIGHUP was sent only to the two stuck HTTP helpers. APT then
unwound, cloud-init completed, and the agent started before timed
load. No proxy settings changed. The setup times are not a clean
backend comparison, and the earlier agent login failure did not recur.

The median gap between paired `add-machine` API calls was 1.06 s on
dqlite and 4.67 s on PostgreSQL. That can expose more overlapping
requests for the same cache entry on dqlite. Once one of two setup
workers stalls, the other proceeds alone, which can explain one stuck
model per affected run. API call spacing is not an APT request trace;
this is a timing hypothesis, not a confirmed cache race.

Both controllers remain healthy with their controller models only.
All workload containers were removed normally. Private phase and
operation CSVs, proxy checks, APT evidence, and resource samples are
under `~/.local/share/juju-pg-poc/bench-fixed-25819-16-20261209/`.

## Fixed-build dense scale rerun (2026-12-08)

Built the clean restacked PoC tip
`25819a65ce24a1e02f98f692e1134fa081268cdc` with `make go-install`
and Go 1.27.4. It contains `e036717ca3`, which prevents duplicate
starts for pending machines already being provisioned. The running
agent on both controllers matched the build, SHA-256
`198c3c6af0da99b7023d2f16930a10881ae1838d21aa8b2712b1b2f30d042dd9`.
The agents reported `dbbackend: dqlite` and `dbbackend: postgresql`
respectively, and the PostgreSQL schemas confirmed the new controller UUID.

| Controller | UUID | LXD VM | Bootstrap |
|---|---|---|---:|
| `bench-dqlite` | `99a00cb5-cb21-4f0f-8b9f-c09e48c0fc53` | `juju-7bd905-0` | 86.90 s |
| `bench-pg` | `66f30dda-c9da-42cc-8a8a-24df119baa12` | `juju-d91ef6-0` | 105.48 s |

Both use the normal Juju client state and matched Ubuntu 24.04 LXD VMs
(4 vCPU, 8 GiB RAM, 12 GiB root disk) and controller charm rev 482.
The new dedicated PostgreSQL server is
`lxd36-pgtest:bench-pg-fixed-db`, instance `juju-d29fd7-0`. It took
245.81 s to provision PostgreSQL 16.15 (`dev-controller`, `fsync=on`,
`full_page_writes=on`, `max_locks_per_transaction=64`, TLS disabled).
The original `bench-pg-db` hosting model was not removed or reused.

The old `bench-pg`, `bench-stock-41`, and temporary
`bench-dqlite-fixed` were removed normally. Normal teardown of the old
`bench-dqlite` timed out after 180 s. With specific approval, only the
failed model `22112624-e1e7-4c96-8cd8-ef9d6b472543` was force-removed.
Normal controller teardown then completed; both the failed container
and old controller VM were confirmed absent. The
[duplicate-start investigation](../investigations/machine-provisioner-retry.md)
retains the evidence.

The benchmark used the unchanged dense harness: one Ubuntu 22.04
workload container and four units per model, up to two setup workers,
and 10 config/status pairs per model at each client count. Each pair
ran sequentially, with dqlite first at 1 and 4 models and PostgreSQL
first at 2 and 8. Client order was ascending through four models and
8, 4, 2, 1 at eight models, matching the earlier eight-model attempt.
The five APT and Snap proxy defaults matched and were verified in
every completed workload model. Cache hits were not measured.
Private results and resource samples are under
`~/.local/share/juju-pg-poc/bench-fixed-25819-20261208/`.

The first four-model dqlite attempt was interrupted after 758.73 s of
setup, with three models ready and one container (`juju-6badc6-0`)
still in cloud-init waiting on APT. The Juju machine service had not
started; this was not the earlier unauthorized login failure. No load
was timed. Three models were removed normally. Normal removal of the
stalled model timed out; its exact UUID was force-removed with specific
approval. All four containers were confirmed absent before retrying with
the same settings. The aborted run and sanitized evidence are in
`dqlite-4/`; the retry is in `dqlite-4-retry/`.

The first two eight-model dqlite attempts each reached seven ready
models before the other timed out at machine readiness. Both stalled
in the same APT/cloud-init step, with the agent still pending. No timed
load ran in those attempts. Each stalled model was force-removed with
specific approval after normal cleanup timed out; the healthy models
were removed normally. The third attempt, recorded on 2026-12-09 UTC
in `dqlite-8-retry-with-proxy/`, retained the original proxy defaults
and completed all phases. One machine took 814.92 s to become ready
after an APT stall recovered during troubleshooting. The 905.31 s setup
includes that delay and is not an ordinary provisioning comparison.

APT-Cacher NG logged `Checked size beyond EOF` and `File exists` for a
Jammy `InRelease` cache file at the start of all four observed stalls.
On the first stalled guest, APT's HTTP sockets to the cache were in
`CLOSE-WAIT`. Fresh requests could retrieve the archive index. This
points to an intermittent cache/download handling problem rather than
a sustained outage or the earlier Juju login failure. It does not
establish why APT failed to recover from the connection close or whether
concurrent requests caused the cache error. No cache settings changed.

| Models | Clients | dqlite (CLI ops/s) | PostgreSQL (CLI ops/s) |
|---:|---:|---:|---:|
| 1 | 1 | 11.06 | 3.84 |
| 2 | 1 | 10.32 | 4.16 |
| 2 | 2 | 20.26 | 7.90 |
| 4 | 1 | 10.26 | 4.10 |
| 4 | 2 | 16.49 | 9.89 |
| 4 | 4 | 25.26 | 32.65 |
| 8 | 1 | 9.49 | 9.47 |
| 8 | 2 | 17.07 | 18.10 |
| 8 | 4 | 24.11 | 15.65 |
| 8 | 8 | 25.84 | 21.76 |

| Models | dqlite setup | PostgreSQL setup | dqlite teardown | PostgreSQL teardown |
|---:|---:|---:|---:|---:|
| 1 | 69.15 s | 75.22 s | 5.35 s | 5.01 s |
| 2 | 74.98 s | 78.93 s | 15.25 s | 10.26 s |
| 4 | 144.03 s | 156.40 s | 27.70 s | 22.18 s |
| 8 | 905.31 s (APT stall) | 297.70 s | 43.04 s | 40.41 s |

Throughput excludes setup, settling, and teardown. PostgreSQL led
at four models/four clients and eight models/two clients; dqlite led at
eight models/eight clients. PostgreSQL `status` p50 at eight models
fell from 608 ms at eight clients to 148 ms at two, but client count
and phase order changed together. The eight-model measurements also
straddled an overnight pause. These are single completed measurements
per cell, not a repeat-balanced concurrency curve or an HA result.

All completed workloads passed token convergence and normal serial
teardown. Final inventory found no workload containers or models,
only the controller and controller-model schemas on the new PostgreSQL
server, and only the two replacement benchmark controllers registered.

## Stock 4.1 sixteen-model dense run (2026-12-08)

Stock `4.1-beta3-ubuntu-amd64` at `11bc591cad` on `bench-stock-41`
completed setup in 560.13 s: all 16 machine agents started and all 64
units converged. The five timed phases and token-settling checks passed
(44.91, 48.06, 40.66, 24.33, and 13.09 CLI ops/s at 16, 8, 4, 2, and
1 clients, respectively). This is one non-reproduction on a stock
revision newer than the PoC's upstream base, not proof of PoC causation
or a matched performance comparison.

Normal serial cleanup took 82.48 s and removed all 16 stock workload
models and containers. The stock controller remains healthy with just
its controller model at the end of that run. It and the failed PoC
dqlite specimen were later removed during the fixed-build redeployment.

See the [investigation handoff](../investigations/stock-41-machine-agent-login.md)
for exact revisions, reproduction commands, resource evidence, and
the proposed machine-only isolation test.

## Eight-model dense attempt (2026-12-08)

Sequential runs used the same `51a23ec847` build, the existing benchmark
controllers, eight models with four planned units per model, and two
setup workers. The planned client order was 8, 4, 2, 1, with 10 config/status
pairs per model per level. PostgreSQL went first and was cleaned up before
dqlite started. The Ubuntu 22.04 LXD image was already present. Both
controllers had identical APT and Snap Store proxy defaults; those
settings were confirmed in all eight dqlite models and three sampled
PostgreSQL models, including both failed ones. Cache hit rates were not
measured.

| Backend | Ready models | Setup stopped | Reason |
|---|---:|---:|---|
| PostgreSQL | 4 of 6 created (8 planned) | 540.47 s | Two agents exited permanently; run interrupted |
| dqlite | 7 of 8 created | 970.60 s | One agent exited permanently; readiness timed out |

On all three failed instances, cloud-init completed, and the machine
agent established a WebSocket connection to the correct controller but
was then rejected with `invalid entity name or password`. It exited
cleanly as far as systemd was concerned, leaving the instance running
with Juju agent status `down`. This occurred before charm deployment in
the affected models. The cause is unconfirmed; the symptom is not unique
to PostgreSQL. Neither backend reached a timed load phase, so the
attempt does not test the parallelism hypothesis.

All six PostgreSQL pilot models were removed; graceful destruction
timed out for one failed model, and the user approved force removal of
both failed PostgreSQL models. Their workload instances and schemas
were confirmed absent, leaving just the two expected PostgreSQL
controller schemas. Seven healthy dqlite pilot models and their
instances were removed normally. At the user's request, the remaining
failed model is retained for diagnosis:
`bench-dqlite:scale-142f39d59f5b47de-3`
(`22112624-e1e7-4c96-8cd8-ef9d6b472543`), instance `juju-472543-0`.
Both controllers and `bench-pg-db` remain up.

Private evidence, including status snapshots, times, host samples, and
sanitized excerpts from all three affected agents, is under
`~/.local/share/juju-pg-poc/bench-eight-models-20261208/`. Diagnose
initial machine-agent login before using an HA run to compare throughput.

## Four-model dense pilot (2026-12-08)

Kept the original dense workload per model and doubled the model count:
four models, four LXD containers, and 16 units per backend. Kept two
setup workers and 10 config/status pairs per model at each of one, two,
and four clients. Reversed the backend order: `bench-pg` completed
including serial cleanup before `bench-dqlite` started. Each load phase
timed 80 CLI operations and excluded token settling.

| Metric | dqlite | PostgreSQL |
|---|---:|---:|
| Workload setup wall time | 138.13 s | 154.87 s |
| `add-model` p50 | 0.64 s | 5.26 s |
| 1 client: aggregate throughput | 13.72 ops/s | 3.90 ops/s |
| 2 clients: aggregate throughput | 25.52 ops/s | 10.09 ops/s |
| 4 clients: aggregate throughput | 43.78 ops/s | 30.59 ops/s |
| `status` p50, 1 / 2 / 4 clients | 74 / 79 / 92 ms | 441 / 419 / 167 ms |
| `config` p50, 1 / 2 / 4 clients | 68 / 74 / 83 ms | 69 / 72 / 88 ms |
| Model teardown wall time | 20.30 s | 20.37 s |

dqlite still led throughput at all tested levels, but the gap narrowed
to 1.43x at four clients. The PostgreSQL `status` speedup began partway
through the two-client phase: the first two models had medians above
450 ms, the later two about 152 ms, and then all four were around 167 ms.
This argues against crediting the gain to four concurrent clients
without changing the phase order and repeating. Five-second host samples
showed no sustained swap-out; PostgreSQL peaked at 3.2 MiB/s during setup.

All phases and final token checks passed. All eight workload containers
were confirmed absent after cleanup, and PostgreSQL retained only its
two expected controller schemas. Both controllers remained healthy.
Raw timings and resource samples are under
`~/.local/share/juju-pg-poc/bench-four-models-20261208/`.

## Dense scale pilot (2026-12-08)

Ran `bench-dqlite` through graceful pilot-model teardown before starting
`bench-pg`. Both used the same `51a23ec847` build, the warm-cache
controller pair below, and [the harness](../scripts/juju-scale.py) as
first published in planning commit `110aa55`. Each run used two models,
one Ubuntu 22.04 LXD container and four units per model (one source and
three sinks), two setup workers, and 10 config/status pairs per model at
each of one and two clients. All phases passed, including final token
convergence and serial model teardown. All four workload containers
were confirmed absent, and only the two expected PostgreSQL controller
schemas remained. Neither controller nor the database was torn down.

| Metric | dqlite | PostgreSQL |
|---|---:|---:|
| Setup wall time | 89.68 s | 79.71 s |
| `add-model` calls, two concurrent | 0.75 s / 0.78 s | 5.15 s / 10.04 s |
| 1 client: aggregate throughput | 9.45 ops/s | 3.88 ops/s |
| 2 clients: aggregate throughput | 16.19 ops/s | 7.97 ops/s |
| 1 client: `status` p50 | 96 ms | 436 ms |
| 2 clients: `status` p50 | 102 ms | 426 ms |
| 1 client: `config` p50 | 106 ms | 68 ms |
| 2 clients: `config` p50 | 123 ms | 68 ms |
| Pilot model teardown wall time | 15.23 s | 8.13 s |

Each throughput figure covers 40 CLI operations, excluding token
settling. dqlite handled more operations per second, driven by faster
`status` calls; PostgreSQL `config` calls were faster. The slower
PostgreSQL model creation did not translate into slower total setup:
the machine readiness waits were longer on dqlite. Model readiness and
placement were checked, but cache and resource conditions were not
balanced across the single runs. In particular, host swap-out peaked at
about 52 MiB/s on dqlite versus 4.7 MiB/s on PostgreSQL, both during
setup. Do not infer standalone database latency or engine capacity.

Raw CSVs, status snapshots, and host/controller/database resource samples
are under `~/.local/share/juju-pg-poc/bench-pilot-20261208/`. No stock,
wide-layout, or HA comparison was run.

## Warm-cache redeployment (2026-12-08)

The original benchmark controllers and dedicated database model were
destroyed gracefully, in the order shown below. The old model and
controller registrations and all three old LXD instances were confirmed
absent before redeployment. The redeploy order was database, PostgreSQL
controller, then dqlite controller, with no overlapping operations.

| Target | Teardown elapsed | Redeploy elapsed | New LXD instance |
|---|---:|---:|---|
| `bench-pg` | 23.054 s | 107.753 s | `juju-ad7137-0` |
| `bench-dqlite` | 3.054 s | 86.804 s | `juju-fa286d-0` |
| `lxd36-pgtest:bench-pg-db` | 18.808 s | 216.498 s | `juju-1a4c33-0` |

Both controller VMs used the same cached Ubuntu 24.04 image fingerprint
as the original run; neither retrieved the image. VM sizing, client,
running agent hash, charm revision, APT proxy defaults, and PostgreSQL
profile were unchanged. Both controllers were active/idle with no
workload models and the correct backend, visible in the user's default
Juju state. The fresh PostgreSQL 16.15 server was active/idle with only
the expected Juju controller and controller-model schemas.

Private logs and new credentials are under
`~/.local/share/juju-pg-poc/bench-warm-20261208/`. These are single setup
and teardown observations; they do not establish a backend performance
difference. Destroy `bench-pg` before destroying its database model.

## Benchmark controllers (2026-12-07)

Both controllers are registered in the user's default Juju client state
(`~/.local/share/juju`, no `JUJU_DATA` override). Each runs one Ubuntu
24.04 LXD VM with 4 vCPU, 8 GiB RAM and a 12 GiB root disk. Both used the
same local controller charm (revision 482), matching client and agent
from `51a23ec847`, and the same APT proxy defaults. Status was
active/idle with a started machine and no workload models. The running
agent SHA-256 matched the retained build on both, and the machine agent
config confirmed each backend.

| Controller | Backend | LXD instance | Bootstrap elapsed |
|---|---|---|---|
| `bench-pg` | PostgreSQL | `juju-f7129f-0` | 178.452 s |
| `bench-dqlite` | dqlite | `juju-d57c5f-0` | 104.674 s |

`lxd36-pgtest:bench-pg-db` is the dedicated PostgreSQL hosting model
(`juju-ba3a06-0`). The published provisioner at `c8dd46a41f` completed
fresh in 256.650 s, waiting for the machine before placing the
integrator. PostgreSQL 16.15 used `dev-controller` (`fsync=on`,
`full_page_writes=on`, `max_locks_per_transaction=64`, TLS disabled);
read-only inventory confirmed only the Juju controller and
controller-model schemas were present after bootstrap.

Bootstrap elapsed times are diagnostic: PostgreSQL went first and
downloaded the VM image; dqlite reused it. Private setup logs and
credentials are under `~/.local/share/juju-pg-poc/bench/`. Use the
matching client at
`~/.local/share/juju-pg-poc/pgpoc-pg-51a23/bin/juju`. Both controllers and
the database were retained. Destroy `bench-pg` before destroying its
separate hosting model; use the 3.6 client for the hosting model.

## PostgreSQL bootstrap smoke (2026-12-05)

The user approved a PostgreSQL-only bootstrap smoke with a new dedicated
server and cleanup of resources created for this run. At clean
`09=51a23ec8474e40e2e4f7cef07a8da69766c508e7`, `make go-install`
completed with `GOMAXPROCS=2`, `GOFLAGS=-p=2` and a private temporary
`GOBIN`. The controller used those matching binaries without
`--build-agent`, Ubuntu 24.04, two cores, 4 GB RAM and a 10 GB disk.
The local `juju-controller` revision-482 charm had SHA-256
`999e27a157d7f279fdf1b016ceb8e1d402c2f31297db333943494a2c259a10fd`.

The dedicated `lxd36-pgtest:pgpoc-smoke-51a23-db` server used PostgreSQL
16.15 and the `dev-controller` profile. Its initial database inventory
contained no Juju or test schemas. Provisioning initially failed because
the integrator was placed before machine 0 started; retrying the
provisioner after machine startup succeeded. An initial bootstrap attempt
with empty isolated client state stopped before creating a controller
because LXD already had a certificate named `juju`; copying the existing
local LXD identity into that isolated client allowed the retry.

The retry exited 0 with a 900-second outer bound and 600-second bootstrap
timeout. Controller `pgpoc-smoke-51a23`, instance `juju-1f082d-0`, reached
active/idle with a started machine. Its agent config reported PostgreSQL;
the deployed `jujuagentd` SHA-256 matched the built binary:
`7858252fb0401d1b0120e9759c4c83ed1b6ffb50c1841c9ae18e97b6b1147ad1`.
PostgreSQL inventory showed controller UUID
`b5438e9f-e555-42aa-8280-1bacd87f5f36`, controller-model UUID
`e3abef7b-913f-4b26-8adb-9c508b1f082d`, 64 controller patches and
161 model patches. This confirms persisted controller and model schemas,
not restart, workload or teardown behavior.

Logs: `/tmp/pg-poc-51a23-smoke-{build,provision,provision-retry,bootstrap,bootstrap-retry}.log`.
Approved cleanup completed: normal controller destruction removed
`juju-1f082d-0`, although its two schemas still existed in the dedicated
database afterward. Normal destruction of hosting model
`pgpoc-smoke-51a23-db` then removed that database and `juju-b0123b-0`.
Both model and instances were confirmed absent; the existing hosting models
and controllers remained. The first hosting-model cleanup command used an
unsupported `-c` option and made no change; the retry used the
`controller:model` target. Private credentials and binaries were removed.
Cleanup logs: `/tmp/pg-poc-51a23-smoke-cleanup-{controller,db,db-retry}.log`.

## Retained PostgreSQL controller (2026-12-05)

At the user's request, a second PostgreSQL controller was bootstrapped at
clean `09=51a23ec8474e40e2e4f7cef07a8da69766c508e7` and retained for
later tests. `pgpoc-pg-51a23` has controller UUID
`c88ecd34-3a52-4f82-88bf-e10071da3af0`, model UUID
`f731478b-9451-4e6b-8d45-7c8fe3574101` and LXD instance
`juju-574101-0`. The controller is active/idle, and its configuration
selects PostgreSQL. The deployed agent SHA-256 matches the built binary:
`7858252fb0401d1b0120e9759c4c83ed1b6ffb50c1841c9ae18e97b6b1147ad1`.
PostgreSQL inventory showed 64 controller patches and 161 model patches.

The server is dedicated to this controller, using PostgreSQL 16.15 and
the `dev-controller` profile in `lxd36-pgtest:pgpoc-pg-51a23-db`,
instance `juju-5ea16d-0`. Its initial inventory had no Juju or test
schemas. As in the preceding smoke, provisioning first failed because the
integrator placement raced machine startup; the retry succeeded.
The bootstrap used the same local charm, constraints and timeout as the
smoke. Logs:
`/tmp/pg-poc-51a23-retained-{build,provision,provision-retry,bootstrap}.log`.

The client, matching agents, isolated Juju state and private bootstrap
configuration are under `~/.local/share/juju-pg-poc/pgpoc-pg-51a23/`.
That directory's `bin/juju` and `juju-data` were used for the subsequent
tests. The controller and database were retained at this point; later
controller cleanup is recorded below. The PostgreSQL D54 checks follow.
After the user-approved provisioning fix, the local tip is
`09=c8dd46a41f`; its only tree difference from this controller's build
revision is the provisioning script, not runtime binaries. The controller
and database remained active/idle after the restack.

## Retained same-binary dqlite controller (2026-12-05)

`pgpoc-dqlite-51a23` was bootstrapped using the retained client and
adjacent agent built at `09=51a23ec8474e40e2e4f7cef07a8da69766c508e7`,
without `--build-agent`. It used the same local controller charm, Ubuntu
24.04, constraints and bootstrap timeouts as the retained PostgreSQL
controller. A separate mode-0600 configuration supplied the same apt
proxy settings without PostgreSQL backend or URL settings. The bootstrap
exited 0; its private log is `/tmp/pg-poc-dqlite-51a23-bootstrap.log`.

The controller UUID is `bab309e7-9e80-4fa9-8659-df8f592ca547`, its
controller-model UUID is `0dd7ef1d-72b9-4d6f-8c8d-16585b3ce7a1`, and
its LXD instance is `juju-3ce7a1-0`. The controller reached active/idle
with its machine started. Its machine agent configuration reports
`dbbackend: dqlite`, and the deployed agent SHA-256 is
`7858252fb0401d1b0120e9759c4c83ed1b6ffb50c1841c9ae18e97b6b1147ad1`,
matching the retained PostgreSQL agent. The dqlite directory contains
Raft metadata and a 4,938,416-byte closed log segment. This establishes
bootstrap and persisted Raft data, not restart or D54 workload behavior.

Both controllers used the isolated Juju state described above;
`--no-switch` left the PostgreSQL controller selected.
The PostgreSQL controller was still active/idle after dqlite bootstrap.
Target each controller explicitly; no cleanup was authorized.

## PostgreSQL D54 continuation (2026-12-05)

The user approved the PostgreSQL scenario first, including normal teardown
of both workload models, while retaining the controller and database.
A matching dqlite controller was subsequently bootstrapped as described
above. The PostgreSQL controller runs binaries built at `09=51a23ec847`.

The run owns `model-secrets-offer` UUID
`def1dc25-d46c-469b-8aa4-12775350336b` and `model-secrets-consume` UUID
`359c5cd0-01a6-4c4a-837e-f17b1b0535c8`. Before workload deployment,
PostgreSQL inventory showed these two model schemas plus the retained
controller and controller-model schemas. The source, Ubuntu and sink
charms are pinned respectively to revisions 6, 79 and 7; the sink has
two units. The cross-model offer and relation are created.

The run-local evaluator requires both sink units to be active/idle and
report `Token is foobar`; its self-check rejected a waiting sink, wrong
token and missing unit. Logs use
`/tmp/pg-poc-d54-51a23-` and evaluator state is under this session's
`files/d54-pg-51a23/`.

Workload readiness passed with all four units active/idle and both sinks
reporting the expected token. A real Ubuntu exec wrote and read a marker.
Both sinks read the shared secret, observed its rotation hook, retained the
tracked old value when peeking, and independently refreshed. The controller
agent restarted with a new process; the marker and mixed tracked secret
revisions survived. Both sinks then lost access on suspension, regained it
on resume, and lost it on revocation, with the expected permission-denied
task results. Final readiness again showed both expected token values.
All four PostgreSQL schemas and patch counts survived the restart.

Normal relation, SAAS, offer and application removal completed, and both
workload models were empty before destruction. Destroying the consumer
model removed only its schema, leaving three; destroying the offer model
removed only its schema, leaving the two retained controller schemas.
All four workload instances were absent afterward. The controller remained
active/idle and its dedicated PostgreSQL server remained in place. Logs
include `ready`, `secrets`, `restart-access`, `teardown-apps`,
`destroy-consume`, `destroy-offer`, and the `before-restart`,
`after-restart`, `after-consume`, and `after-offer` inventories under the
prefix above. This does not establish a dqlite pass at this revision.
The token was set before the relation was established, so this run did
not verify a live post-relation configuration change.

A separate bounded check recreated the offer and consume models with UUIDs
`e0815968-f037-4335-82ac-c0bf6b33f559` and
`4f77118b-f698-4f42-82d5-71ff179c2ee4`. With the relation connected,
both sink units were idle and waiting for the absent token; setting
`token=foobar` then made both active/idle with `Token is foobar`.
An initial evaluator assertion incorrectly expected an active remote
endpoint before setting the token; the source was correctly blocked with
`Set the token`. The corrected precondition and strict readiness check
passed. Both additional models were destroyed normally, consumer first,
and their schema removals were verified separately. The controller and
database remained active at that point.

The PostgreSQL D54 checks passed across these two executions, not in one
continuous workload run. The subsequent same-revision dqlite evaluation
is recorded below.
Additional logs use `/tmp/pg-poc-d54-51a23-token-`.

## Dqlite D54 and cross-controller continuation (2026-12-05)

The same-revision dqlite D54 workload uses `model-secrets-offer` UUID
`5dc095fb-c81b-4cad-86d5-8f4a5b577530` and `model-secrets-consume` UUID
`32f75686-2036-41a4-8222-33d97953b252`. Both sinks waited for a token on
the connected relation and became active/idle with `Token is foobar` after
the live change. The Ubuntu exec marker, both-unit secret reads, rotation
notifications, peek and refresh passed. After restarting the dqlite agent
(PID 9794 to 10404), the marker and mixed tracked secret revisions
survived; suspension, resume and revocation produced the expected access
results on both sinks. Normal relation, SAAS, offer and application removal
completed, then the empty consumer and offer models were destroyed in that
order. Read-only dqlite `namespace_list` inventories confirmed that each
destruction removed only its model UUID; the controller model and all
three separate cross-controller models remained. The four D54 workload
instances were absent afterward.

Separate cross-controller relations were created before migration, with
source revision 6 and two sink revision-7 units in each direction. Model
UUIDs are:

| Controller | Model | UUID |
|---|---|---|
| PostgreSQL | `d54-cross-pg-offer` | `0bc199a7-9c69-4345-8a96-eb29e69adceb` |
| PostgreSQL | `d54-cross-pg-consume` | `87865284-65ff-461f-8bd2-f6eeaf49caa2` |
| dqlite | `d54-cross-dqlite-offer` | `dd721e2b-9ce2-44ce-8afe-a8d210348a17` |
| dqlite | `d54-cross-dqlite-consume` | `63a85161-9062-4dff-8e3d-2f556ea02e5b` |

Both directions passed live token delivery and two-unit secret rotation,
peek and partial refresh. Both controller agents were restarted; the
PostgreSQL agent PID changed from 10780 to 11136. In both directions,
mixed tracked revisions survived and suspension, resume and revocation
produced the expected access results. The PostgreSQL-to-dqlite final
readiness check passed. The dqlite-to-PostgreSQL final readiness check
failed: its 600-second wait expired after suspension, resume and
revocation because the source offer reported zero active connections out
of one, while the remote endpoint and both sinks reported active/idle and
the expected token. The cause of the status discrepancy is unconfirmed.

The strict readiness filter was self-tested for missing, waiting and
wrong-token sinks. Private logs use `/tmp/pg-poc-d54-dqlite-51a23-` and
`/tmp/pg-poc-d54-cross-`.

Both migration dry runs reported that migration could proceed. The dqlite
D54 offer model migration to PostgreSQL (`3ee0a34b-3c6b-4568-85d8-ad26e5c36f68`)
reached import but aborted on PostgreSQL error SQLSTATE 42601: the model
importer executes `PRAGMA defer_foreign_keys = 1`
(`domain/modelimport/state/model/import.go:977`). The source model returned
to available on dqlite with its marker and workload intact before the D54
teardown. PostgreSQL inventory confirmed the failed target model schema
was absent.

The separate PostgreSQL cross-offer model migrated to dqlite
(`9b25b708-b499-4b60-849b-380fb528cf03`). Its UUID was preserved, the
target model was available and its source unit active/idle; the source
model and schema were absent from PostgreSQL. After migration, a new
`roundtrip` token reached both dqlite consumers. Regranting its previously
revoked secret restored both consumers' access; a further rotation,
peek, refresh and revocation worked on both. The consumer's displayed
offer store still named the original PostgreSQL controller and its relation
displayed `joining` despite this live propagation; this is not a clean
relation-status pass. These are migrations of different models, not a
successful round trip. Migration logs use `/tmp/pg-poc-d54-migrate-`.
Both controllers and the four cross-controller models were retained at the
end of testing; the two secret grants tested above were revoked. The user
subsequently requested their destruction, as recorded below.

## Test-controller cleanup (2026-12-05)

At the user's request, both test controllers were destroyed normally with
`--destroy-all-models`, without force. First `pgpoc-pg-51a23` and its
consumer model were destroyed, then `pgpoc-dqlite-51a23` and its three
remaining cross-controller models. Both commands exited 0; the isolated
client lists no controllers, and the controller and workload LXD
instances from this run are absent. Logs:
`/tmp/pg-poc-51a23-destroy-{pg,dqlite}-controller.log`.

The separate PostgreSQL hosting model `lxd36-pgtest:pgpoc-pg-51a23-db`
was not a controller-destruction target and remained active/idle on
`juju-5ea16d-0`.
Read-only inventory confirmed that the workload schemas were removed,
while `juju_controller` and the controller-model schema
`juju_f731478b-9451-4e6b-8d45-7c8fe3574101` remained; the controller model
was recorded as dying. No manual schema cleanup was performed. Inventory:
`/tmp/pg-poc-51a23-destroy-after-inventory.log`.

The user then requested destruction of the dedicated database and its
hosting model. Normal `destroy-model --destroy-storage` exited 0 and
removed all four filesystems. The model UUID
`b720b032-2a42-4096-8c25-f9a0ce5ea16d` and LXD instance
`juju-5ea16d-0` are absent; the hosting controller and `pgtest` model
remain. The database and its residual schemas were removed with the model.
Log: `/tmp/pg-poc-51a23-destroy-database-model.log`.

## Prerequisites

Stage 8 runtime tasks and required Stage 6 coverage pass at a recorded
revision. The dedicated U11 cross-model secrets task must be implemented
and verified before the functional milestone. PostgreSQL model import/export
is deferred, not an implicit smoke-test requirement.

## 09-functional: define, then run the correctness scenario

Before dispatch, agree a pinned charm/workload, readiness/completion
signals, bounded waits, controller/model names and cleanup. Include:

1. Run `make go-install` at the recorded revision with a temporary
   `GOBIN`. Bootstrap with that directory's explicit client and adjacent
   agent/hook tools, without `--build-agent`. Supply
   `db-backend=postgresql`, `db-url` and any agreed `db-ca-cert` through a
   private bootstrap config file outside both repositories (mode 0600),
   rather than putting credentials in recorded commands or process args.
2. Prove controller/model persistence is in PostgreSQL, not just that a
   bootstrap command exited successfully.
3. Add a model, deploy and exercise a real operation, observe convergence
   through status/watchers, and check a controller restart reopens the
   existing namespaces.
4. Remove the application and destroy the added model; wait for completed
   teardown and verify only its schema is dropped.
5. Validate the agreed cross-model relation/secrets scenario, informed by
   U11's approved multi-unit semantics. Do not call the PoC functional
   while that fix is still deferred.
6. Repeat correctness checks with default dqlite from the same PoC source
   revision, using real built agent binaries. `juju_4` is optional reference
   evidence, not a substitute for this regression test.

Record failures, skips, revisions and redacted logs. Do not assume an empty
error log or successful `status` proves all operations above completed.
New production failures return to the owning stage; no opportunistic
scope expansion in the smoke-test task.

## 09-token-resume: evaluate the hook/settings-version mismatch

Status: investigation open; next steps recorded, not a chosen fix. The user
has since destroyed the original controllers; continue from retained
evidence. Any new live experiments require separate approval. Controller
debugging is deferred at the user's request. The observations below apply to
`pg-poc/09-bootstrap` at `f3340c67107829347ee750f7e40e806e563411e9`.
No production code was changed during the evaluation or investigation.

On 2026-11-18 the user explicitly removed this finding as a blocker for
the remaining D54 checks and approved a fresh disposable run and cleanup.
The investigation criteria below remain relevant to the upstream design,
not prerequisites for run 6. That approval does not authorize token
debugging, changes to the original evidence or cleanup of old schemas.

The acceptance signal is the token visible to every expected consumer,
not only an active remote endpoint, an idle agent or an acknowledged
settings version. Current database snapshots cannot reconstruct the
settings or cache contents at the time of the empty hook read.

Next steps, in order:

1. Preserve the retained logs, database snapshots and hook output. Continue
   with static inspection and artifact analysis; the original models can
   no longer be queried or repaired. Correlate the recorded source databag,
   its settings hash and both sinks' persisted versions. Use the database
   queries below for comparable future inspections. Record snapshots with
   UTC timestamps and distinguish inspection-time state from the 00:38:10
   UTC hook-time observations.
2. Trace the version and settings paths independently, then identify where
   they can diverge during resume. Start at
   `domain/relation/state/{relation.go,related_unit_watcher.go}` and
   `apiserver/facades/agent/uniter/watcherrelationunit.go` for watcher
   selection and conversion of settings hashes into versions. Follow
   `internal/worker/uniter/remotestate/watcher.go`,
   `relation/{resolver.go,state.go}` and
   `runner/context/{contextfactory.go,cache.go}` under that uniter directory
   for hook selection, version persistence and remote-settings cache
   invalidation. Evaluate coalesced resume/settings events, version changes
   between hook selection and execution, and interleaved action contexts.
   The source/log follow-up below narrows this to a concrete ABA/read-skew
   window without establishing that it caused the original incident.
3. Reproduction is optional, not a prerequisite for source-based diagnosis.
   Before any live reproduction, obtain approval for disposable controllers
   with separate offer/consume models. Pin the same source revision
   and charms as D54, with two consumers. Begin with one suspend/resume
   cycle per backend and no concurrent `juju exec` calls; observe through
   status, logs and read-only database queries. If both pass, run a separate
   case with the original D54 action/secret-read interleaving. Bound each
   convergence wait at 600 seconds. Stop at the first mismatch and preserve
   the new models too; cleanup needs separate approval.
4. For a failing case, correlate the version selected for the hook, whether
   its settings read used a cache, the value returned, the version persisted
   after completion, and the next watcher notification. Use existing scoped
   logging first. Any additional instrumentation is a separately reviewed
   change, not permission to attach a debugger or modify the live agents.
   Build a deterministic regression in the owning watcher/resolver/cache
   package once this distinguishes a missed event from stale read data or
   incorrect version acknowledgment. Cover the relevant event ordering
   and action interleaving; do not infer a dqlite-only defect from one run.
5. Before another D54 acceptance run, correct the evaluator's readiness
   check: require every expected sink unit to be present, active/idle and
   reporting `Token is foobar`. Demonstrate that one waiting sink, a wrong
   token or a missing unit fails the check. After a separately approved fix,
   repeat the affected scenarios on both backends and both mixed-CMR
   directions, including the secret/restart checks. Use targeted `-race`
   tests and bounded stress for changed concurrent code; validate real
   dqlite and PostgreSQL if the persistence layer changes.

Stop conditions: no speculative production fix or new controller debugging
for this separate token investigation. Its acceptance criteria are not
gates for the scoped run 6. Publishing the research or code stack does not
authorize new live experiments.

### Run 6: approved remainder of D54 (2026-11-18)

Status: **scoped D54 passed; disposable cleanup complete** on 2026-11-19,
at clean source `a1a9610167763bd96f9e7f2f442457300f469343`.
The user approved a fresh PostgreSQL/dqlite run and disposable cleanup,
excluding the independently investigated token mismatch as an acceptance
blocker. A waiting sink is allowed only for the recorded token-delivery
condition; both expected consumers must still exist and their agents must
be idle. Missing units, hook errors and unrelated unhealthy states fail.
Both sinks reported active/idle and `Token is foobar` at the final workload
checks on both backends. The exception was not needed for those checks;
this run does not resolve or supersede the earlier upstream finding.

The run used private client state and binaries under
`/home/jameinel/.copilot/session-state/792fd8dc-d510-4485-8c00-5dc99c79a1a4/files/d54-run6/`.
At the user's request, the final build used `make go-install` from the PoC
worktree with `GOMAXPROCS=2`, `GOFLAGS=-p=2` and temporary
`GOBIN=.../d54-run6/bin.nEPJ1P`. Both controllers were bootstrapped using
that directory's client and adjacent agent/hook tools, without
`--build-agent`. Neither the shared installed binaries nor source changed.
The installed agent and both uploaded agents had identical SHA256:
`195607013dc52f0ca95009790e809dcaf67787acc1f485d8d6edfaad124ea9f9`.
The client SHA256 was
`09b11cdd4455e0b8bc492d88dcc7131decfd974f5ef943cf00018e83f883154b`.
Both agents reported `4.1-beta3.1`.

Both bootstraps used Ubuntu 24.04, two cores, 4 GB RAM, a 10 GB root disk,
and the same downloaded `juju-controller` revision-482 charm file
(deployed locally; PostgreSQL status displayed local revision 0).
Model A ran Ubuntu revision 79 on Ubuntu 24.04 and dummy-source revision 6
on Ubuntu 22.04. Model B ran two dummy-sink revision-7 units on Ubuntu
22.04. All workload charms used `latest/stable`.

The disposable targets were `pgpoc-pg-r6`, `pgpoc-dqlite-r6` and dedicated
PostgreSQL hosting model `lxd36-pgtest:pgpoc-d54-r6-db`. The hosting script
used PostgreSQL 16.15 and `dev-controller` durability (`fsync` and
`full_page_writes` enabled), not the shared unit-test profile. It ran on
`juju-e40d6b-0` at `10.12.45.227`. All convergence waits were bounded at
600 seconds. Historical controller namespaces and the shared `pgtest`
server were outside the write/cleanup scope.

| Backend | Controller UUID | Controller-model UUID | Controller instance |
|---|---|---|---|
| PostgreSQL | `9af5a991-b2c2-40e9-85b5-8f6fce24388f` | `9fe680f5-b1ec-48bc-887c-c7f2b437938f` | `juju-37938f-0` |
| dqlite | `0efa5dab-d3cd-4cf4-86c3-3324141925b2` | `e793e1fa-10b0-4411-8629-62326c810206` | `juju-810206-0` |

| Model | PostgreSQL UUID | dqlite UUID |
|---|---|---|
| `model-secrets-offer` | `2cbd0614-cf27-494f-8646-1505a5b508a1` | `45cd31b4-07cb-4f38-81f6-5bb98887ccc0` |
| `model-secrets-consume` | `8168a4a9-1871-48c8-8f72-9451a1ddfdfb` | `823a0084-4400-46fd-8924-06113b199502` |

Passed on each backend:

1. Actual agent config selected `postgresql` or `dqlite`, respectively.
   PostgreSQL created its real namespaces; dqlite had Raft segments and
   snapshots. All four expected workload units converged to active/idle.
2. A real Ubuntu exec wrote and read `/tmp/d54-marker`.
3. Both consumers read an application-owned secret (`foo=bar`) by URI
   and label. Stable, secret-specific hook baselines were zero; rotation
   to `bar2` raised each unit's count to one.
4. Both consumers retained cached `bar`, could peek `bar2`, and stayed on
   `bar` after peeking. Refreshing only unit 0 left unit 1 behind.
5. Restarting the controller agent preserved the marker, controller/model
   UUIDs, and mixed tracked revisions. Unit 1 could still peek and then
   refresh. PostgreSQL retained 61 controller patches and 158 patches in
   each model namespace.
6. Suspension denied both consumers; resume restored both; revocation
   denied both again. Each denial had a nonzero task result and
   `permission denied`, rather than an arbitrary exec failure.
7. Normal relation, SAAS, offer and application removal completed without
   force. Both workload models became empty, including machine removal,
   and were then destroyed normally, consumer first.
8. PostgreSQL's exact schema set changed from four to three to two:
   only the removed model's schema disappeared at each step. The other
   model and controller remained available. Read-only queries through the
   native dqlite REPL showed `namespace_list` changing from three model
   namespaces to two to one, preserving the controller-model UUID.

Cleanup also completed without force. Both controllers were destroyed.
As expected, PostgreSQL retained its controller and controller-model
schemas; automatic controller-wide schema cleanup remains outside the
product requirement. After verifying no run-owned instances remained,
the approved cleanup tool dropped exactly those two residual schemas,
selected by this run's controller UUID. The dedicated database then had
no Juju/test schemas or other sessions, with `login_hook` and `public`
unchanged. The hosting model and all its storage were destroyed.

The final LXD inventory exactly matched the original four instances:
`apt-cache`, `juju-2569cc-0`, `juju-2569cc-1` and `juju-a4d64a-0`.
Neither run controller remained registered, and the hosting model was
absent. Run-private client credentials, database URL/config and temporary
binaries were removed; evaluator and non-credential evidence remain.
Read-only inventories of the default shared database at `10.12.45.201`
were empty before and after the run. This does not locate or establish the
status of schemas on any other historical database target; none was
selected for cleanup.

Setup/evaluator corrections, not PoC runtime failures:

- The first `--build-agent` invocation ran from the main checkout and
  shipped stock dqlite agents. Backend verification caught this before
  any PostgreSQL acceptance claim. That invalid controller and its
  workloads were normally destroyed. The temporary `make go-install`
  workflow replaced it; matching uploaded hashes and backend config
  were verified before the accepted runs.
- The private client reused the existing localhost credential without
  deleting or replacing shared LXD trust. Automatic credential discovery
  still logged a duplicate `juju` identity warning, but imported
  credentials allowed both bootstraps to succeed.
- The evaluator was corrected for omitted zero connection counts in
  status JSON and `remove-offer`'s selected-model requirement. Only
  private client state was switched; shared model selection was not.
  Recorded readiness snapshots were tied to the exact asserted response.

An initial credential-import parse error exposed the existing LXD client
private key in command diagnostics. The user was informed. Shared trust
was not rotated because other controllers may depend on it; coordinated
credential rotation remains an operational follow-up, not a PoC fix.
Temporary export/import files and the run-private credential copy were
removed. No credential material is recorded in this plan.

Evidence uses prefix `/tmp/pg-poc-a1a9-d54-run6-`, including:

- `go-install.log`, `pg-bootstrap-prebuilt.log`, `dqlite-bootstrap.log`.
- `pg-secrets.log`, `pg-restart-access.log`,
  `dqlite-secrets.log`, `dqlite-restart-access.log`.
- `pg-teardown-apps-final.log`, `pg-after-remove-{consume,offer}.log`,
  `dqlite-teardown-apps.log`,
  `dqlite-after-remove-{consume,offer}-namespaces.log`.
- `pg-residual-cleanup.log`, `pg-empty-final.log`, `server-destroy.log`,
  `final-lxd-inventory.log`, `retained-{before,after}.log`.

The run-local evaluator is `evaluate.sh` under the session directory
above. This establishes scoped correctness, not performance or resolution
of the separately investigated hook-context design.

## 09-compare: three cases

After correctness, agree and run the experiment in BENCHMARKS.md:
stock upstream, PoC dqlite and PoC PostgreSQL. Pin the upstream revision
and both PoC builds. Record total deployment resources and material
configuration differences, not just controller process usage.

Acceptance is reproducible, interpretable measurements with correctness
preserved, not a promised speedup. Start with single controllers; Stage 10
follows. Workload, scale, repetitions and TLS comparison remain open and
must be fixed before assigning the run.

## 09-same-db-guard: stop two controllers sharing one database (proposed)

Status: proposed, not approved or scheduled. Raised by the user on
2026-10-28 after a manual bootstrap ran alongside run 1: one database per
controller is accepted (D3), but a second bootstrap against a database that
already holds a controller should fail clearly, so users cannot damage
themselves. Whether run 1 was in fact disturbed by that manual bootstrap is
unknown; its failures (U15/U16) are deterministic and do not need it.

What exists (read from the code, not yet exercised live):

- `BootstrapPostgres` (`internal/database/bootstrap_postgresql.go`) creates
  `juju_controller` and `juju_<controller model uuid>` in one transaction and
  fails with `ErrSchemaExists` ("bootstrap requires a database with no Juju
  state") if either exists. A concurrent second bootstrap blocks on the
  first's uncommitted schema and then fails the same way.
- It runs on the controller machine in bootstrap-state, so the user finds out
  only after the instance is provisioned and the agent installed, and only
  through the bootstrap output.
- The model schema is keyed by the new controller model UUID, so a second
  bootstrap collides only on `juju_controller`.

Gaps to check and decide:

1. Live check: bootstrap a second controller at a database that holds a
   (failed or complete) first one. Record the client output, what is left on
   the machine/LXD, and whether the first controller is untouched.
2. Early failure: a client-side pre-flight at `juju bootstrap`. The client may
   not reach the database, so it can only be best effort (fail if it can
   connect and finds `juju_controller`; otherwise warn and go on). It would
   link the PostgreSQL driver into the client. Open choice.
3. Runtime ownership: nothing at runtime checks that `juju_controller` belongs
   to this agent's controller. The recorded controller UUID is in the schema
   (the cleanup tool reads it). A controller pointed at another controller's
   database, for example by a mistaken restore or controller join
   configuration,
   would open it without complaint. Options: `pgWorker` compares the stored
   controller UUID with the agent's at start and fails fatally on a mismatch
   (like D50), or only at bootstrap. Open choice; needs a decision before
   work.
4. Failure clean-up stays manual (D52); do not make bootstrap drop schemas.

Stop conditions: do not add a lock or a second ownership table before the
live check shows the existing guard is insufficient.

## Post-destroy PostgreSQL validation (2026-11-12 UTC)

The user reported running `destroy-controller` for both `pgpoc-dqlite` and
`pgpoc-pg`. At 03:41 UTC, read-only catalog and ownership queries against
database `juju` at `10.158.110.204:5432` found **incomplete PostgreSQL
cleanup**:

| Schema | Result |
|---|---|
| `juju_controller` | Still present: 95 tables, 20 views, 187 indexes and 4 sequences |
| `juju_7d1c9ee0-8da6-4f5a-81df-a92067c5f98c` | Still present: 253 tables, 59 views, 443 indexes and 5 sequences |
| Four workload-model schemas listed in the evaluation below | All absent |

Both surviving Juju schemas are owned by `charmed_juju_owner`. The controller
row still identifies `f28bf008-6149-44c9-84a2-680c26b01c06`; its controller
model remains registered as activated with life `dying`, and its UUID remains
in the namespace registry. There were no other client sessions in `juju`
and no prepared transactions. The hosting PostgreSQL database and extension
objects remain; the `public` schema has no relations.

Neither PoC controller remains in the local client registry, and no known
PoC controller/workload instance was found across LXD projects. No schema,
database or other resource was removed during validation. This establishes
workload-schema removal, not complete controller cleanup or model-by-model
schema-removal isolation.

Read-only evidence:
`/tmp/pg-poc-post-destroy-postgresql-validation-20261112.json` and
`/tmp/pg-poc-post-destroy-postgresql-ownership-20261112.json`.

Automatic controller-wide namespace cleanup is
[desired future work](11-future-work.md#11-controller-teardown), not a PoC
acceptance gate. The D52 script, `scripts/postgresql-poc/drop-juju-schemas.py`,
remains the explicit PoC cleanup workaround.

## 09-functional run log

### Run 1: PostgreSQL bootstrap (2026-10-28, `09=950bba743e`, no code changes)

`make juju jujuagentd`, then `juju bootstrap localhost pgpoc-pg
--config <0600 file> --build-agent`. The controller machine started and
created both schemas (`juju_controller` with 61 patches, the controller
model with 156), so the runtime path from Stage 8 works. Bootstrap never
completed; the `bootstrap` worker failed repeatedly:

1. First attempt: `ensuring controller application: exposing controller
   application: inserting exposed endpoints to CIDRs: null value in column
   "application_endpoint_uuid" ... (23502)`. U15 / X44: a nullable primary
   key column used for the wildcard endpoint. Not fixed; needs a schema
   design choice.
2. Every retry: `saving agent binary metadata ... current transaction is
   aborted (25P02)`. U16 / X18: `RegisterAgentBinary` queries after a
   primary key conflict. A consequence of the first failure's retry, but a
   real portability defect. Not fixed.

Also seen, probably secondary: `api-address-setter: getting network for
controller unit "controller/0": unit not found`.

Cleanup: the container was deleted with `lxc delete -f` (`kill-controller`
hung on the unreachable API), the client entry removed with `juju
unregister`, and both schemas dropped with `drop-juju-schemas.py
--controller`. The database was left with no Juju schemas.

Next: the user wants U15 split out as an upstream fix (NULL in a primary
key is a bad design; see `4.1-nullable-primary-keys` in UPSTREAM-PLAN.md),
with U16 beside it. Once both exist, cherry-pick them under D43 onto their
owning stage (or apply a PoC-local workaround meanwhile), restack, and re-run. Expect further
bootstrap findings; no dqlite run has been made yet.

### Run 2 (2026-11-05, `09=14d1ea2f36`)

Prerequisites: U15 (juju/juju#23710, #23723) and U16 (juju/juju#23728)
cherry-picked onto Stage 5 under D43 on base `5259edff43`
([record](../history/upstream-fixes-2026-12-29.md#poc-reconciliation-onto-5259edff43-2026-11-05));
PostgreSQL server `lxd36-pgtest` provisioned with the Stage 1 script
(disposable profile); network boolean fix (05-BOOT-FIXES) applied first.

`make juju jujuagentd`, then `timeout 1500 juju bootstrap localhost pgpoc-pg
--config ~/.config/juju-pg-poc/bootstrap.yaml --build-agent` (0600 file with
`db-backend`, `db-url` and apt proxy settings; no `--debug`, which may log
the URL). Bootstrap returned 0, but `juju status` hung: machine agent login
failed with 42803 (`mci.instance_id` not grouped) in agentpassword
`MatchesMachinePasswordHashWithNonce`. U15 and U16 no longer appeared.

The four agentpassword tests that cover the query fail on PostgreSQL; the
package had never been run there. This prompted sweep 2
([Stage 6](06-compatibility.md#postgresql-sweep-2)).

Fixed on Stage 5 (`ada2a852ee`) and Stage 6 (`283a00f630`, now `fa75871904`). Teardown: `lxc
delete -f`, `juju unregister pgpoc-pg --no-prompt`, drop both schemas.

### Run 3 (2026-11-05, `09=ba634a0f13`)

Bootstrap returned 0 and `juju status` works: machine 0 started. The
`controller` application unit stays at "agent initialising": its uniter
fails with 42803 (`sre.revision_uuid`) in secret
`getSecretsRevisionExpiryChanges`. That is 05-SECRET-X16, deferred until
after the D42 gate; it was taken up then because it blocks bootstrap.

Fixed on Stage 5 by `5e70fcbc84`, `0ed13ff885` and `3a8f0090c2` (unitstate
`updateCharmSecret`, the next site on the uniter path). The run 3
controller's API still answered, but its unit stayed "agent
initialising". Teardown on 2026-11-05 was manual, as for run 2: `lxc
delete -f juju-ebeba2-0`, `juju unregister pgpoc-pg --no-prompt` and
`drop-juju-schemas.py --controller 4c1af278-94bd-4f9b-8e87-8a6608a37823`.
`destroy-controller` was not tried, because controller removal still has
open X16 sites (U22). The database was left with no Juju schemas.

### Run 4 (2026-11-11, `09=75223c9543`)

The final-tip 142-package sweeps completed with the known PostgreSQL
catalog-teardown failures and the dqlite nullable-BOOLEAN failure; see
[Stage 6](06-compatibility.md#final-tip-sweeps-2026-11-11). `make juju
jujuagentd` succeeded. The previous private bootstrap config pointed to an
old database host, so `~/.config/juju-pg-poc/bootstrap-75223c.json`
was generated mode 0600 from the current test database URL. Inventory
before bootstrap showed no controller, model or test schemas and no other
database sessions.

PostgreSQL bootstrap created controller and controller-model schemas and
started LXD instance `juju-c5b53b-0`, but the controller API never came up.
The bootstrap worker repeatedly timed out connecting to Charmhub while
resolving `juju-controller`; HTTPS probes from both host and container
timed out. The user confirmed Charmhub was down. This is an external
blocker, not evidence of a PoC code failure.

The bootstrap client was killed without running its default failure cleanup;
the instance and agent were left running. Controller UUID is
`9606321a-81ab-4f1f-8ad7-597769b998c9`; controller model UUID is
`74761cfd-a5bc-4dfb-8114-14e2f1c5b53b`. Both PostgreSQL schemas were
initialised, and the local controller entry `pgpoc-pg` existed. The
bootstrap client exited 137 and the run is **incomplete**; no status,
model workload or D54 scenario has been verified. Log:
`/tmp/pg-poc-75223c-bootstrap.log`.

Later, the user stopped and unregistered the controller. After the user
approved the specific targets, the controller-specific cleanup tool
dropped both schemas. A subsequent inventory showed no controller, model
or test schemas and no other sessions; `public` and `login_hook` remained.
Reassess a fresh bootstrap after Charmhub recovers.

### Bootstrap retry preparation (2026-11-11, `09=f3340c6710`)

The PostgreSQL and real-dqlite sweeps completed without failures at this
tip; see [Stage 6](06-compatibility.md#catalog-teardown-dependency-check-2026-11-11).
`make juju jujuagentd` succeeded, and the private bootstrap configuration
remained mode 0600. The database inventory showed no controller, model or
test schemas and no other sessions. Build log:
`/tmp/pg-poc-f334-bootstrap-build.log`.

Although `charmhub.io` responded over HTTPS, connections to
`api.charmhub.io` timed out from the host and an existing LXD controller.
All six IPv4 addresses returned by DNS timed out from the host. This
establishes an API connectivity problem from these locations, not whether
the service was globally unavailable. With user approval, the bootstrap
retry was deferred until API connectivity is restored; no controller or
bootstrap resources were created in this attempt.

### Run 4: prerequisites and next steps

Prerequisites, in order:

1. Done 2026-11-05: 05-unitstate-relation-key (`1afd3b9434`) and
   05-X16-rest (`52a0eea6ee`, `367f754dd6`, `640d3bcabf`), restacked to
   `09=760f3b675f` and re-run on PostgreSQL. `destroy-controller` may now
   be tried; removal controller has no X16 left.
2. Done at `09=a3818782aa`: the
   [PostgreSQL re-sweep](06-compatibility.md#postgresql-re-sweep) ran at
   `-p 8`. Triage its failures and skips for the functional workload.
3. Run 4 created fresh schemas and started the instance without prior
   cleanup, but could not complete during the Charmhub outage. The failed
   resources have since been cleaned up with user approval. After recovery,
   reassess bootstrap and the D54 scenario, then run the dqlite comparison
   from the same revision.

### Run 5: successful PostgreSQL bootstrap (2026-11-11, `09=f3340c6710`)

Charmhub's API returned HTTP 200 from the host and an existing LXD
controller. The configured PostgreSQL database had no controller, model
or test schemas and no other sessions. The PoC checkout was clean at
`f3340c67107829347ee750f7e40e806e563411e9`; `make juju jujuagentd`
succeeded with `GOMAXPROCS=2` and Go `-p 2`.

From the PoC checkout:

```bash
timeout --kill-after=30s 900s env GOMAXPROCS=2 GOFLAGS=-p=2 \
  /home/jameinel/go/bin/juju bootstrap localhost pgpoc-pg \
  --config ~/.config/juju-pg-poc/bootstrap-75223c.json \
  --config bootstrap-timeout=600 --build-agent --keep-broken --no-switch
```

The private config remained mode 0600; no database URL was put in command
arguments or recorded output. Bootstrap returned 0 and created LXD instance
`juju-c5f98c-0` at `10.158.110.124`. The built agent reports
`4.1-beta3.1`. `juju-controller` revision 482 on `4.1/stable` converged
to active, with `controller/0` active/idle and machine 0 started.

Read-only database inventory verified:

- `juju_controller`: initialised, 61 patches, controller UUID
  `f28bf008-6149-44c9-84a2-680c26b01c06`.
- `juju_7d1c9ee0-8da6-4f5a-81df-a92067c5f98c`: initialised,
  158 patches, model `admin/controller`, belonging to that controller.

The machine agent config explicitly records `dbbackend: postgresql`.
Restarting `jujuagentd-machine-0.service` succeeded; the API returned
status again, with the controller unit active/idle. The subsequent database
inventory retained the same controller/model UUIDs and patch counts.

Evidence:

- Build: `/tmp/pg-poc-f334-bootstrap-retry-build-20261111.log`.
- Bootstrap: `/tmp/pg-poc-f334-bootstrap-run5-20261111.log`.
- Initial status: `/tmp/pg-poc-f334-run5-controller-status.json`.
- Post-restart status:
  `/tmp/pg-poc-f334-run5-controller-status-after-restart.json`.
- Post-restart inventory:
  `/tmp/pg-poc-f334-run5-pg-inventory-after-restart.log`.

No workload models were created and no cleanup ran. `pgpoc-pg` remains
registered and running. This establishes bootstrap and controller-agent
restart, not the full functional milestone. Next: run D54's two-model
workload, cross-model secrets and approved teardown, then the same-revision
dqlite scenario. PostgreSQL tests and sweeps must not share this database
while the controller is using it.

### Run 5: D54 PostgreSQL workload (2026-11-11, `09=f3340c6710`)

The remaining evaluation started from the healthy run 5 controller, with
no code changes. Both models were created with `--no-switch`, and every
subsequent command explicitly selected `pgpoc-pg` or its model.

| Model | UUID | Applications / pinned artifacts |
|---|---|---|
| `model-secrets-offer` | `29a2db74-a30b-4b1e-8e2b-7be6c79fd9dd` | `ubuntu` revision 79, `latest/stable`, Ubuntu 24.04; `dummy-source` (`juju-qa-dummy-source`) revision 6, `latest/stable`, Ubuntu 22.04 |
| `model-secrets-consume` | `b2ae6c01-80e4-44da-811d-ef838db48cd5` | `dummy-sink` (`juju-qa-dummy-sink`) revision 7, `latest/stable`, Ubuntu 22.04, two units |

The offer was `admin/model-secrets-offer.dummy-source`, endpoint `sink`;
the consumer added it as SAAS `dummy-source` and related
`dummy-sink:source` to `dummy-source:sink`. Database inventories verified
both model schemas were initialised with 158 patches, alongside the
unchanged controller and controller-model schemas.

Passed checks, with each convergence wait bounded at 600 seconds:

1. All four workload units became idle. A real `juju exec` on `ubuntu/0`
   wrote `/tmp/d54-marker` and read back `d54-pgpoc-pg`.
2. Setting `dummy-source token=foobar` made the source active, propagated
   active status to the remote endpoint and left both sink units idle.
   The offer reported one active connection.
3. An application-owned secret with test content `foo=bar` was granted
   to the source relation. Both sink units read it by URI and label.
4. Rotating to `foo=bar2` triggered a `secret-changed` hook on each sink
   unit, measured against stable per-unit status-history baselines.
   Both units retained `bar` in their tracked revision, saw `bar2` with
   `--peek`, and retained `bar` after peeking.
5. Refreshing only `dummy-sink/0` left it tracking `bar2` while
   `dummy-sink/1` still tracked `bar`; the behind unit could peek `bar2`.
6. Restarting `jujuagentd-machine-0.service` restored an active/idle
   controller. The Ubuntu marker and each unit's different tracked
   revision survived; the behind unit could still peek and then refresh
   `bar2`. All four namespaces retained their UUIDs and patch counts.
7. Suspending the relation denied secret access to both sink units.
   Resuming restored access to both. Revoking the grant again denied both.
   The expected denied operations returned nonzero task codes with
   `permission denied`; they are successful negative checks, not unexpected
   failures.

The initial local evaluator incorrectly required stdout from every
successful exec task; `secret-grant` legitimately returned code 0 without
stdout. The evaluator was corrected to accept omitted stdout, the existing
secret was reused, and the secret evaluation passed. This was not a Juju
production failure; no code repository files were modified.

The reusable evaluator is a session artifact:
`/home/jameinel/.copilot/session-state/15a46cf0-e580-4d60-97ba-476508025f4a/files/d54.sh`.
Its `ready`, `secrets` and `recheck` phases were run for `pgpoc-pg`.
Evidence:

- Workload operation and token: `/tmp/pg-poc-d54-pg-ready-20261111.log`.
- Secrets: `/tmp/pg-poc-d54-pg-secrets-retry-20261111.log`.
- Restart, suspension, resume and revocation:
  `/tmp/pg-poc-d54-pg-restart-revoke-20261111.log`.
- Initial workload inventory:
  `/tmp/pg-poc-d54-pg-models-inventory-20261111.log`.
- Post-restart inventory:
  `/tmp/pg-poc-d54-pg-before-teardown-20261111.log`.
- Pre-teardown status:
  `/tmp/pg-poc-d54-pg-offer-before-teardown.json` and
  `/tmp/pg-poc-d54-pg-consume-before-teardown.json`.

**User-requested stop:** after reviewing the exact cleanup targets, the user
selected "Preserve these models and stop before teardown". No relation,
SAAS, offer, application, model or schema was removed. Both workload models,
their four LXD instances and both PostgreSQL schemas remain, along with
`pgpoc-pg`. The secret grant remains revoked.

At this stop, D54 was **partially verified**, not complete: normal
relation/application/model teardown and schema isolation remained untested,
and `pgpoc-dqlite` had not been bootstrapped. The user subsequently authorised
the dqlite comparison without PostgreSQL teardown and approved mixed CMR in
both directions; that continuation is recorded below. Cleanup still needs
explicit target approval. Do not run PostgreSQL test sweeps against this live
database.

### Dqlite comparison and bidirectional mixed CMR (2026-11-11, `09=f3340c6710`)

The user authorised continuing without PostgreSQL teardown, and explicitly
selected both mixed-backend directions. All tests used the unchanged source
revision `f3340c67107829347ee750f7e40e806e563411e9`, the built client and
real agent binaries. No code repository files were modified.

| Scenario | Observed result |
|---|---|
| PostgreSQL, same controller | Previously recorded workload, both-unit secrets and agent restart checks passed; preserved models still active/idle |
| Dqlite, same controller | Exec, secret and restart checks passed; final token-status check failed for `dummy-sink/1`, so the full workload is not verified healthy |
| PostgreSQL offerer -> dqlite consumer | Token propagation, both-unit secrets, separate restarts of both controllers and access-control checks passed |
| Dqlite offerer -> PostgreSQL consumer | Token propagation, both-unit secrets, separate restarts of both controllers and access-control checks passed |

#### Dqlite controller and original D54 workload

From the PoC checkout:

```bash
timeout --kill-after=30s 900s env GOMAXPROCS=2 GOFLAGS=-p=2 \
  /home/jameinel/go/bin/juju bootstrap localhost pgpoc-dqlite \
  --config bootstrap-timeout=600 --build-agent --keep-broken --no-switch
```

Bootstrap returned 0. Controller UUID:
`7b2b3422-2fd3-433d-8f64-21c9fce9c97b`; instance `juju-1c1412-0`,
address `10.158.110.187`; controller-model UUID:
`20b068f6-ef10-4ec3-8a1b-09a0a11c1412`. The agent reports
`4.1-beta3.1`, and the controller charm is revision 482 on `4.1/stable`,
matching PostgreSQL. Its machine config explicitly says `dbbackend: dqlite`;
`/var/lib/juju/dqlite` contains Raft segments and metadata. No PostgreSQL
bootstrap config was supplied.

The D54 workload used the same charm revisions, channels, bases and unit
counts as PostgreSQL. Its two model UUIDs are:

- `model-secrets-offer`: `10a2ba32-091e-4cec-8712-bcf61717004a`.
- `model-secrets-consume`: `fc34b97f-64f9-416f-8888-27b436a94f2c`.

The evaluator's `deploy`, `ready`, `secrets` and `recheck` phases completed.
The Ubuntu exec/filesystem check, secret reads by URI/label on both sink
units, per-unit rotation hooks, cached/peek/refresh semantics, mixed tracked
revisions across controller-agent restart, suspension/resume and revocation
all passed. These were correctness checks, not performance measurements.

**Unresolved final-state finding:** the stricter final status assertion
required every workload unit to be active/idle. In
`pgpoc-dqlite:model-secrets-consume`, `dummy-sink/0` reports active/idle
with "Token is foobar", but `dummy-sink/1` reports waiting/idle with
"Waiting for token". Its status has a `since` time of 19:38:10-05:00 and
was still present in the final 20:32 snapshot. The scripted readiness check
had required the remote endpoint to be active and both sink agents idle;
that did not establish token convergence on both units. The successful
secret checks do not waive this workload failure.

No root cause was established; do not attribute this to dqlite, PostgreSQL,
the charm or a particular SQL query without further evidence. After the
finding was reported, the user selected "Record the finding and preserve all
resources". No corrective config changes, forced hooks, code fixes or
teardown were attempted. The IDE had no debug session/configuration targeting
the affected running LXD agent; no debugger was started.

#### Isolated mixed-backend relations

Each direction used separate models, one pinned `juju-qa-dummy-source`
revision 6 and two `juju-qa-dummy-sink` revision 7 units, all on Ubuntu 22.04
and `latest/stable`. Existing D54 models/relations were not reused or removed.

| Controller | Model | UUID |
|---|---|---|
| `pgpoc-pg` | `model-secrets-offer-pg-to-dqlite` | `f7e06a7e-79b8-44b2-8d69-63a74c2b29bc` |
| `pgpoc-dqlite` | `model-secrets-consume-pg-to-dqlite` | `1a87b74c-3d7f-448d-8dfb-5dabd5213979` |
| `pgpoc-dqlite` | `model-secrets-offer-dqlite-to-pg` | `f49fda52-9ad3-4f63-87cd-b0daa27e1af7` |
| `pgpoc-pg` | `model-secrets-consume-dqlite-to-pg` | `e662590c-fae4-4ac8-80ed-36dca86b4b64` |

Each source offered `dummy-source:sink`. The opposite controller consumed
the fully qualified offer as SAAS `dummy-source` and related
`dummy-sink:source` to `dummy-source:sink`. Setting `token=foobar` propagated
to both sink units. Final snapshots confirmed active/idle and "Token is
foobar" for every mixed-model source and sink unit.

Both directions passed the same two-unit secret read, rotation hook,
cached/peek and mixed-revision checks as D54. With unit 0 refreshed and unit 1
still behind, the PostgreSQL controller agent was restarted and both
directions rechecked; then the dqlite controller agent was restarted and both
directions rechecked again. Each unit's tracked revision survived each
restart, and the behind unit could still peek the newest revision.

Finally, unit 1 refreshed; suspending each offering relation denied both
consumer units, resuming restored access, and revoking each grant denied
both again. All checks returned their expected results. Negative access
checks deliberately produced nonzero task codes with `permission denied`.

The PostgreSQL inventory retained the original four namespaces and showed
the two added mixed-model schemas initialised with 158 patches each.
Controller/model UUIDs were unchanged after the restarts.

#### Evidence and retained state

The session evaluator now accepts the offering controller, phase, optional
consuming controller and model-name suffix. Mixed runs used:

```bash
bash "$EVAL" pgpoc-pg deploy-cmr pgpoc-dqlite -pg-to-dqlite
bash "$EVAL" pgpoc-dqlite deploy-cmr pgpoc-pg -dqlite-to-pg
```

Here `EVAL` is the session artifact path recorded above. The corresponding
`cmr-ready`, `secrets`, `cmr-persist` and `cmr-recheck` phases produced:

- Dqlite comparison:
  `/tmp/pg-poc-d54-dqlite-{bootstrap,deploy,ready,secrets,restart-revoke}-20261111.log`.
- PostgreSQL -> dqlite:
  `/tmp/pg-poc-cmr-pg-to-dqlite-{deploy,ready,secrets,pg-restart,dqlite-restart,revoke}-20261111.log`.
- Dqlite -> PostgreSQL:
  `/tmp/pg-poc-cmr-dqlite-to-pg-{deploy,ready,secrets,pg-restart,dqlite-restart,revoke}-20261111.log`.
- Model inventories:
  `/tmp/pg-poc-cmr-{pgpoc-pg,pgpoc-dqlite}-models-20261111.json`.
- PostgreSQL namespace inventory:
  `/tmp/pg-poc-cmr-mixed-pg-inventory-20261111.log`.
- Final workload statuses:
  `/tmp/pg-poc-final-<controller>-<model>-20261111.json`, including the
  unresolved original dqlite consumer in
  `/tmp/pg-poc-final-pgpoc-dqlite-model-secrets-consume-20261111.json`.

All eight workload models, their applications, relations, offers and SAAS,
both controllers and all six PostgreSQL namespaces remain. Test secret
grants are revoked; relations were resumed. No teardown ran on either
backend. Full D54 acceptance still requires investigating the original
dqlite token-status finding and separately authorised teardown/schema
isolation checks. Both mixed-backend CMR directions passed the checks above;
this is not evidence for HA, model migration or performance claims.

#### Follow-up: original dqlite sink token investigation

Observed through 2026-11-12 02:49 UTC, continuing the local 2026-11-11
evaluation. No agents were restarted, hooks retriggered, relations changed
or resources removed during this investigation.

The initial dqlite readiness snapshot and unit logs show both sink units
active with `Token is foobar` at 00:36:55 UTC. During suspension they
processed relation-departed/broken at 00:38:09. On resume, both processed
relation-created/joined and their first relation-changed at 00:38:10.
Both first changed hooks read an empty token and set waiting status.
Unit 0 then processed another changed hook, read `foobar` and became active.
Unit 1 did not process that recovery hook.

The installed revision-7 hook runs `relation-get token`, writes the result
to `/var/run/dummy-sink/token` and sets its status from that result. A later
read-only `juju exec` comparison found an empty last-hook token file on
unit 1, but an explicit `relation-get -r source:0 - dummy-source/0` returned
`token=foobar` on both units. This is not merely an incorrect status message.

At the user's request, direct database reads compared the original
`model-secrets-consume` models, without attaching a debugger. PostgreSQL was
queried inside a read-only transaction using the existing credential-safe
psql helper. Dqlite was queried through the agent's read-only database REPL,
opening model `fc34b97f-64f9-416f-8888-27b436a94f2c`; no live SQLite files
were opened directly.

Both databases contain an alive, unsuspended relation 0, relation-unit rows
for both sinks and the source, and `token=foobar` in the source unit's
`relation_unit_setting` rows. The sinks' own settings contain their network
addresses, not the token; the token belongs to the remote source databag
and is shared by both consumers.

| Backend | Source settings-hash prefix | Current settings version | Sink 0 recorded version | Sink 1 recorded version |
|---|---|---|---|---|
| dqlite | `e3d84ef9` | `4136104582745174885` | same | same |
| PostgreSQL | `d48149de` | `7306027391828636772` | same | same |

Full source settings hashes:

- dqlite: `e3d84ef9aeb09a45a22e7cb16154a3176fcf83c8dcda8d347a638186dffb3e7c`
- PostgreSQL:
  `d48149de593a0240be30e5405efbdabe2e7bd9c61444e37e67e2150b9b5452d9`

The versions above use `domain/relation/state/relation.go`'s `hashToInt`:
the first eight bytes of the hash string interpreted little-endian. Both
`unit_state_relation` records already acknowledge the current source
settings version, including the waiting dqlite unit. Neither has a
changed-pending entry. Both uniter states are at `op: continue`,
`opstep: pending`, rather than a pending or failed hook.

The database therefore says unit 1 should have access to the token and
already records its current version as delivered. The relation resolver
compares remote and recorded versions, so equal versions do not generate
another changed hook. This narrows the unresolved failure to consistency
between hook delivery, its recorded version and the settings it read;
the token is not missing from the current database. These snapshots do not
establish which watcher/context transition caused that inconsistency, or
prove that it is backend-specific.

Final status still showed dqlite unit 0 active/idle, dqlite unit 1
waiting/idle, and both PostgreSQL sinks active/idle. Both controller agent
services remained active with their earlier start times.

Additional evidence:

- `/tmp/pg-poc-sink-investigation-unit{0,1}-log-20261111.log`
- `/tmp/pg-poc-sink-investigation-relation-get-{0,1}-20261111.json`
- `/tmp/pg-poc-sink-investigation-pg-db-20261111.log`
- `/tmp/pg-poc-sink-investigation-dqlite-db-20261111.log`
- `/tmp/pg-poc-sink-investigation-db-version-comparison-20261111.log`

The local log paths are supporting artifacts, not files included in this
repository. The timeline, selected database values and unresolved conclusion
above are retained here so the finding does not depend on those artifacts
remaining available.

#### Source/log follow-up: fixed hook versions and an ABA timing window

Inspected on 2026-11-12 through 03:12 UTC at the same PoC revision,
`f3340c67107829347ee750f7e40e806e563411e9`. This used source inspection,
existing unit/controller logs and local hash calculations, not a new
reproduction, debugger session or production change.

The fuller existing logs establish an initialization overlap:

| UTC on 2026-11-12 | Existing log observation |
|---|---|
| 00:37:50 | Source and both sink unit workers stopped during the planned controller restart. |
| 00:38:01 | Source and sink 1 workers restarted; sink 1's uniter started in this second. |
| 00:38:02 | Source uniter started. |
| 00:38:06 | Sink 0 workers and uniter restarted. |
| 00:38:09 | Source and sinks processed the suspension departure/broken hooks. |
| 00:38:10 | Source ran joined hooks issuing `relation-set token=foobar`; both sinks' first resumed changed hooks read empty. |
| 00:38:10-11 | Sink 0's additional changed hook read `foobar`; sink 1 had no corresponding recovery hook. |
| 00:41:16-28 | A later planned controller restart restarted both sink workers without a recovery changed hook on sink 1. |

These are second-resolution timestamps, not a total ordering across machines.
The source's installed revision-6 charm writes the token in
`sink-relation-joined`; there is no installed `sink-relation-changed` hook.
It issued the same token for both resumed joins. The relevant automatic
consumer hook is relation-changed after relation-joined, not config-changed.

The inspected code establishes the following, with paths relative to the
PoC checkout:

- `internal/worker/uniter/relation/resolver.go:188-205` selects the guaranteed
  post-joined changed hook with the current watcher snapshot's member
  version. The version is selected before execution.
- `internal/worker/uniter/operation/runhook.go:287-291` commits that same
  `hook.Info`; its `RemoteStateChanged` method at lines 350-353 is empty.
  `internal/worker/uniter/relation/state.go:103-135` records
  `hi.ChangeVersion`. This path does not replace a running hook's version
  with the latest version at completion.
- `internal/worker/uniter/runner/context/contextfactory.go:238-260`
  invalidates the remote unit cache before a relation hook.
  `internal/worker/uniter/runner/context/cache.go:72-95` then fetches and
  caches settings lazily.
  `api/agent/uniter/relationunit.go:144-173` sends no selected version with
  `ReadRemoteSettings`. The read can therefore observe a different
  databag state from the earlier version-selection snapshot.
- `domain/relation/state/relation.go:2475-2490` hashes sorted settings;
  `hashToInt` at lines 2125-2134 derives the watcher version from that hash.
  Restoring identical settings restores an identical version, including
  after deleting and recreating relation-unit membership.
- `domain/removal/state/model/relation.go:490-555,652-683` archives settings
  and deletes membership, settings and their hash in one transaction.
  `domain/relation/state/relation.go:1773-1883` creates membership and its
  initial settings on reentry. Remote replacements in
  `domain/relation/state/remoterelation.go:404-443` also update settings
  and their hash in the same transaction. No split settings/hash write
  was found in these paths; the read-skew window is between watcher
  selection and hook reads.
- `internal/worker/uniter/relation/resolver.go:340-362` compares versions
  with `!=`, so a repeated version cannot distinguish restored content
  from the earlier occurrence of that content.

Using the observed source addresses and the repository's exact
`key + " " + value + " "` hashing format, a local `sha256sum` calculation
reproduced the full current token-bearing hash `e3d84ef9...` recorded above.
Omitting only `token` produced
`2e5381471a5cafcdf66736bf2725f3c337cde40e8026d75492c1174f99a26c1e`.
The token-bearing and address-only versions are distinct; this candidate
does not depend on a hash collision. The address-only calculation is not
a historical database observation.

A concrete interleaving permitted by these paths is:

1. A resumed hook selects version A while the consumer watcher still
   reports the token-bearing settings.
2. Scope reentry/CMR propagation replaces them with address-only settings B
   before the hook's first `relation-get`. Cache invalidation works, but
   the fresh read obtains no token and caches that result.
3. The source's joined hook restores the same token and addresses, yielding
   A again. Watcher snapshots can return to A while the hook is executing;
   the running hook does not consume those snapshots.
4. The hook completes and persists its originally selected A. The resolver
   compares it with current A and schedules no recovery changed hook.

This explains how a hook can read empty yet acknowledge the current
token-bearing version without completion-time version advancement or a
lost watcher notification. Sink 0 could select B and then see A, producing
its observed additional hook. These are candidate orderings, not measured
hook-version values: the retained INFO logs do not record the selected
versions, cache reads or CMR databag/hash transitions at subsecond
resolution. The existing controller log window supplied no such evidence.
Consequently, the exact cause of the original incident remains open, and
the finding is not established as dqlite-specific.

The user clarified the required transactional contract on 2026-11-12 UTC:
record the immutable context X actually made available at hook start,
not the latest context Y at completion. Charms may skip intermediate
content, but must be notified when current content differs from their
last delivered context. This is a serious correctness concern, not merely
an incorrect status display.

The next evaluation must establish coherent snapshot delivery and
acknowledgment, not just choose a change token that cannot repeat.
An increasing revision alone does not prevent a trigger from being paired
with newer content fetched during execution. A hook given A must keep
reading A; it may skip an intermediate B if current content returns to A.
A hook given B must receive a later A update when current content returns
to A, even if an earlier hook had already seen A.

The unclaimed upstream breakout
[relation-hook-context-snapshot](../upstream/relation-hook-context-snapshot/status.md)
records this contract, deterministic acceptance cases and diagnostic
guidance for confused units in the wild. No implementation design has
been selected and no fix or new live experiment is authorized by this
record.

Additional retained local evidence:

- `/tmp/pg-poc-sink-investigation-unit{0,1}-full-window-20261111.log`
- `/tmp/pg-poc-sink-investigation-source-window-20261111.log`
- `/tmp/pg-poc-sink-investigation-controller-window-20261111.log`

#### Read-only database comparison queries

For PostgreSQL, use the existing credential-safe psql helper with a
`BEGIN READ ONLY` transaction, bounded statement timeout and
`SET LOCAL search_path TO "juju_b2ae6c01-80e4-44da-811d-ef838db48cd5"`.
Do not print the database URL or run test suites against this live database.
For dqlite, use `jujuagentd db-repl --machine-id 0` on `juju-1c1412-0`
and `.open fc34b97f-64f9-416f-8888-27b436a94f2c`. Query through the
read-only cluster connection, not a copy of the live SQLite files.

These queries work in either selected model database:

```sql
SELECT
    r.relation_id, r.suspended, u.name, s.key, s.value, h.sha256
FROM relation AS r
JOIN relation_endpoint AS re ON re.relation_uuid = r.uuid
JOIN relation_unit AS ru ON ru.relation_endpoint_uuid = re.uuid
JOIN unit AS u ON u.uuid = ru.unit_uuid
JOIN relation_unit_setting AS s ON s.relation_unit_uuid = ru.uuid
LEFT JOIN relation_unit_settings_hash AS h
    ON h.relation_unit_uuid = ru.uuid
WHERE r.relation_id = 0
    AND u.name = 'dummy-source/0'
    AND s.key = 'token';

SELECT
    u.name, s.key, s.value
FROM unit_state_relation AS s
JOIN unit AS u ON u.uuid = s.unit_uuid
WHERE u.name IN ('dummy-sink/0', 'dummy-sink/1')
    AND s.key = '0'
ORDER BY u.name;
```

The first query must return `foobar` and the corresponding source hash.
The second returns each sink's YAML state; compare `members.dummy-source/0`
with the hash-derived version above. Equal versions alone are not workload
acceptance: check each unit's actual token status independently.
