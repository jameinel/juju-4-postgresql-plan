# Handoff: Juju PostgreSQL scale and HA benchmarks

## Start here

This is the PostgreSQL PoC planning repository. Read [Stage 10](../stages/10-ha.md)
for the completed benchmarks, [the archive index](../benchmarks/README.md)
for the portable raw CSVs, and [BENCHMARKS.md](../BENCHMARKS.md) for the
harness contract. [Stage 9](../stages/09-bootstrap.md) holds the earlier
mixed baselines. Do not mix the stock-upstream breakout workflow with
PoC runtime work.

All benchmark controllers (`bench-dqlite`, `bench-pg`, `bench-pg-ha`),
their workload models, and database hosting models `bench-pg-db` and
`bench-pg-ha-db` were removed on December 10. Verified no benchmark LXD
instances or local controller registrations remained. The unrelated
Juju 3.6 `lxd36-pgtest` controller, its `pgtest` model, and `apt-cache`
were untouched. Nothing needs to be stopped or cleaned up before new
work. Recheck live inventory before provisioning.

## What is established

- The pinned PoC build is `25819a65ce24a1e02f98f692e1134fa081268cdc`
  in `../postgresql-poc`; the saved matched binaries are under
  `~/.local/share/juju-pg-poc/bench-fixed-25819-20261208/bin/`.
  Use the normal Juju client state and explicit controller/model targets.
- The four matched split runs (two backends, one or three Juju
  controllers) passed 50 timed phases and 25 write settling checks
  each. At 16 clients, dqlite averaged 68.04 reads/s and 52.22 writes/s
  on one controller, versus 42.98 and 5.35 on three. PostgreSQL averaged
  60.15 and 86.68 on one, versus 61.37 and 79.74 on three. These were
  CLI acknowledgments, not per-token propagation or equivalent database
  fault tolerance. Both PostgreSQL topologies used one durable primary
  with database TLS disabled.
- PostgreSQL peaked at 56 sampled sessions on one Juju controller and
  163 on three. The original 112 limit failed during model creation;
  increasing it to 224 was a workaround. Keep the
  [PostgreSQL-team discussion](../stages/11-future-work.md#11-postgresql-connection-scaling)
  separate from replication. The telemetry login did not expose other
  sessions' activity states.

## Resume the replicated comparison

The approved next comparison is three Juju controller VMs against
three PostgreSQL instances with `synchronous_commit=on`, Patroni strict
mode, and **one required synchronous standby**. The first attempt
verified those live settings and a standby-first, multi-host URL
with `target_session_attrs=read-write`. That established bootstrap and
steady-state writer selection, not recovery after promotion. No fault
was injected.

The attempt timed out before any timed phase. The first two containers
used refreshed Jammy image `b8547cc8c50b` via the Juju Jammy LXD alias
and their machine agents started in about 31 seconds. All four units
in each model stayed `initialising` past the 900-second deadline.
Unit logs show that uniter workers started; neither the image, the
parallel setup, nor replication has been established as the cause.
The third model was created during cancellation and was empty.

Start with a small setup/convergence diagnostic. Preserve the Juju
build, verified replication policy, and workload shape; change one
variable at a time when comparing serial versus two-worker setup or
the upstream versus refreshed Jammy image. Verify final-token
convergence before attempting the full sweep. Resume the 16-model
steady-state workload only after that gate. Treat promotion and
acknowledged-write survival as a separate correctness experiment.
Use a smaller matched pilot for TLS overhead; leave TLS and pool changes
out of the replication comparison.

The host-private root is `~/.local/share/juju-pg-poc/`. Under
`bench-pg-replicated-25819-20261210-CdPTIY/` are the Patroni/SQL
preflight results, saved unit and machine log excerpts, cloud-init
timings, and teardown logs. Earlier raw host telemetry and diagnostic
logs are under the sibling directories named in the archive index.
The archive is sufficient for timing analysis without Copilot session
state. Do not copy DB URLs, bootstrap config, credentials, or raw
agent configuration into Git.
