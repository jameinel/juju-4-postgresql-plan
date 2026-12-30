# fix(schema): make singleton joins explicit

Five schema views use joins without a predicate. SQLite accepts these as
Cartesian joins, but SQL requiring a join condition rejects the definitions.

Use an unconditional left join for the controller in `v_model_all`, so a
model remains visible with a NULL controller UUID before the controller row
exists. Use explicit cross joins for the singleton model in the secret
permission and owner views, and for the singleton agent version in the
machine and unit target-version views. The latter views continue to omit
rows until their singleton exists.

The change modifies 4.2 base schema definitions, not released 4.1 schema
files or the export format. No supported 4.2 in-place upgrade depends on
these base definitions. Cross-minor migration imports into a fresh
destination database; this view-only change requires no data transformation.

Earlier [juju/juju#23695](https://github.com/juju/juju/pull/23695) made a
storage detach query's Cartesian join explicit in 4.1 to correct join
precedence. This change addresses separate predicate-free schema views.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc.
- [x] Comments saying why design decisions were made.
- [x] Go unit tests covering missing and present singleton rows.
- [ ] ~Integration tests in `tests/`~; functional QA is described below.
- [ ] ~`doc.go` changes~; schema evolution policy is unchanged.

## QA steps

Use a development host with LXD configured and network access to Charmhub.
From this branch, build the client and a controller snap containing the
change. Use a disposable controller:

```sh
make install
export PATH="$(go env GOPATH)/bin:$PATH"
juju bootstrap lxd x29-qa --build-agent --build-snap
juju add-model -c x29-qa x29
juju deploy -m x29-qa:x29 ubuntu
```

Wait for `juju status -m x29-qa:x29` to show the machine and unit started.
Create a model-owned secret and grant it to the application:

```sh
juju add-secret -m x29-qa:x29 x29-secret token=example
juju grant-secret -m x29-qa:x29 x29-secret ubuntu
juju show-secret -m x29-qa:x29 x29-secret --reveal
juju models -c x29-qa
juju status -m x29-qa:x29 --format yaml
```

Expect the secret to contain `token: example` and an `access` entry with
`target: application-ubuntu` and `role: view`. The model remains visible.
In the YAML status, check `juju-status.version` under the machine and under
`applications.ubuntu.units.ubuntu/0` for the running agent versions.
The schema test separately checks target versions. Destroy the disposable
controller when finished:

```sh
juju destroy-controller x29-qa --destroy-all-models --no-prompt
```

## Documentation changes

None; the CLI and API behavior are unchanged.

## Links

**Related PR:** [juju/juju#23695](https://github.com/juju/juju/pull/23695).

~Issue and Jira card: none.~
