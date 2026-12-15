feat: batch last model login writes

Persist model login timestamps in batches instead of starting a write
transaction for every user authentication. Under login-heavy workloads,
those individual transactions compete with useful controller work,
especially with three dqlite voters.

Each controller queues the latest login time per model and username and
flushes roughly every five seconds. A flush uses one transaction with an
upsert per changed pair, not one SQL statement for the entire batch.
Failed batches remain pending for retry. The write skips missing users
and models and preserves a newer timestamp already in the database.

Last connection is now best-effort: reads can lag and controller restart
can lose unflushed timestamps. The separate login security event and
existing API audit filters are unchanged. Model import still writes the
provided historical timestamps directly.

## Checklist

- [ ] Code style: imports ordered, good names, simple structure, etc.
- [ ] Comments explaining design decisions and asynchronous completion.
- [x] Go unit tests for queueing, retry, and batch persistence.
- ~Shell integration suite changes.~
- [x] `doc.go` added for the new worker.

## QA steps

On an initialized LXD host, build `juju` and `jujuagentd` side by side
from each revision using the same Dqlite dependencies. Run the following
on the merge base and PR head in turn, using a distinct controller name
and client data directory for each. Set `PLAN_SRC` to the checkout of
`jameinel/juju-4-postgresql-plan`.

```sh
export GOBIN="$(mktemp -d)"
make juju jujuagentd JUJU_BUILD_NUMBER=401
export PATH="$GOBIN:$PATH"
export JUJU_DATA="$(mktemp -d)"
controller="login-batch-qa-$(date +%s)"
project="$controller"
lxc --force-local project create "$project" \
  -c features.images=false -c features.profiles=false
juju add-credential localhost --client \
  -f "$HOME/.local/share/juju/credentials.yaml"
juju bootstrap localhost "$controller" --project "$project" \
  --bootstrap-base ubuntu@24.04 \
  --bootstrap-constraints 'virt-type=container cores=4 mem=4G' --no-switch
juju status -m "$controller:controller"
```

Wait for the controller unit to be active and idle. On hosts with an
existing packaged agent of the chosen version, choose an unused build
number. Verify the running agent hash matches the local `jujuagentd`.

```sh
node=$(juju status -m "$controller:controller" --format json |
  jq -r '.machines["0"]["instance-id"]')
lxc --force-local --project "$project" exec "$node" -- \
  sha256sum /var/lib/juju/tools/machine-0/jujuagentd
sha256sum "$GOBIN/jujuagentd"
juju model-config -m "$controller:controller" \
  'logging-config=<root>=INFO;juju.database=TRACE;juju.security=INFO'
sleep 7
log=/var/log/juju/machine-0.log
start=$(lxc --force-local --project "$project" exec "$node" -- stat -c %s "$log")
seq 50 | xargs -P 16 -I '{}' juju status \
  -m "$controller:controller" --format json >/dev/null
lxc --force-local --project "$project" exec "$node" -- tail -c "+$((start+1))" "$log" |
  grep -c 'authn_login_success:user-admin'
sleep 6
lxc --force-local --project "$project" exec "$node" -- tail -c "+$((start+1))" "$log" |
  grep -E 'with query:|^INSERT INTO model_last_login '
juju model-config -m "$controller:controller" --reset logging-config
```

Expect 50 login success events on both builds. Correlate upserts with
their transaction IDs: baseline logins each reach `COMMIT`; on the PR a
burst entirely within one flush interval produces at most one upsert
for this user and model. A burst across a flush boundary can produce
two. SQL trace can show retry attempts as well as transactions that
reach `COMMIT`. The existing audit-log filter still excludes status-only
conversations.

For the mixed workload that exposed the hotspot, use the same storage,
controller sizing, and 4x4 paired layout on both revisions. This runs
application `juju config` changes that drive charm hooks and relation
updates, not `juju model-config` calls against empty models. Leave SQL
tracing disabled for timed trials.

```sh
juju add-unit -m "$controller:controller" controller -n 2
juju status -m "$controller:controller"
```

Wait for all three controller machines to show `voter` and `has-vote`
before running the timed workload.

```sh
manifest="$JUJU_DATA/workload.json"
python3 "$PLAN_SRC/scripts/scale-setup.py" \
  --controller "$controller" --models 4 --pairs-per-model 4 \
  --manifest "$manifest"
python3 "$PLAN_SRC/scripts/scale-workload.py" --manifest "$manifest" \
  --readers 16 --writers 16 --write-rate 1 \
  --duration 60 --trials 5 --trial-delay 60
```

All final tokens should converge. Compare successful `status` and
`config` calls per second, p95 latencies, and database retry counts.
The short login-burst check shows whether batching reduces login
transactions; the mixed test measures whether it reduces contention
for application work.

```sh
juju destroy-controller "$controller" --destroy-all-models \
  --destroy-storage --no-prompt
lxc --force-local --project "$project" list
lxc --force-local project delete "$project"
```

## Documentation changes

Update the internal login-updater contract to distinguish queueing from
persistence. No client command or API response format changes.

## Links

- [Tracing Juju performance](https://discourse.charmhub.io/t/understanding-juju-performance-with-tracing/21130)
- [Scale workload scripts](https://github.com/jameinel/juju-4-postgresql-plan/tree/main/scripts)
