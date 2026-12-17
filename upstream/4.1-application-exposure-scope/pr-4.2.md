The endpoint exposure tables use a NULL endpoint UUID to mean "all" endpoints.
SQLite permits NULL in their composite primary keys, allowing duplicate
wildcard rows; standard SQL requires primary-key columns to be non-NULL.

Separate application-wide space and CIDR exposure from endpoint-specific
exposure, and require endpoint UUIDs in the latter tables. The combined
view, API and empty-string wildcard retain their existing semantics.
Writers, watchers, space removal and application removal handle both
scopes. Forced space removal deduplicates exposure already on alpha.

The 4.1-to-4.2 model transformation splits legacy exposure by scope and
collapses duplicate wildcard rows. The released 4.1 export format stays
unchanged. Regenerated 4.2 export, import and recovery code carries the
new tables. The primary-key schema guard exempts single-column INT lookup
keys until the independent lookup-key change is integrated.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

Build this branch and bootstrap a dedicated 4.2 controller:

```sh
make install
juju bootstrap lxd qa42 --build-agent
juju add-model -c qa42 expose42
juju deploy -m qa42:expose42 ubuntu-lite
juju add-space -m qa42:expose42 qa-space
juju add-space -m qa42:expose42 qa-gone
```

Wait for the unit to become active. Expose both scopes and verify them:

```sh
juju expose -m qa42:expose42 ubuntu-lite \
  --to-spaces alpha,qa-gone --to-cidrs 10.0.0.0/24
juju expose -m qa42:expose42 ubuntu-lite --endpoints ubuntu \
  --to-spaces alpha,qa-gone,qa-space --to-cidrs 10.42.0.0/16
juju show-application -m qa42:expose42 ubuntu-lite
juju remove-space -m qa42:expose42 qa-gone
```

The output contains the wildcard and `ubuntu` entries with the requested
spaces and CIDRs. Unforced removal is refused because the space is used.

```sh
juju remove-space -m qa42:expose42 qa-gone --force -y
juju show-application -m qa42:expose42 ubuntu-lite
juju unexpose -m qa42:expose42 ubuntu-lite --endpoints ubuntu
juju show-application -m qa42:expose42 ubuntu-lite
juju unexpose -m qa42:expose42 ubuntu-lite
juju show-application -m qa42:expose42 ubuntu-lite
juju expose -m qa42:expose42 ubuntu-lite --to-spaces qa-space
juju remove-application -m qa42:expose42 ubuntu-lite --no-prompt
```

Forced removal keeps alpha once in each scope and preserves the CIDRs.
Endpoint unexpose preserves wildcard exposure; full unexpose removes it.
Application removal completes without foreign-key errors.

For migration, set `J41` and `J40` to separate 4.1 and 4.0 client binaries.
Bootstrap a source with the 4.1 client and expose both scopes:

```sh
export J41=/path/to/juju-4.1
export J40=/path/to/juju-4.0
"$J41" version
"$J40" version
"$J41" bootstrap lxd src41
"$J41" add-model -c src41 expose41
"$J41" deploy -m src41:expose41 ubuntu-lite
"$J41" add-space -m src41:expose41 qa-space
"$J41" expose -m src41:expose41 ubuntu-lite \
  --to-spaces alpha --to-cidrs 10.0.0.0/24
"$J41" expose -m src41:expose41 ubuntu-lite --endpoints ubuntu \
  --to-spaces qa-space --to-cidrs 10.42.0.0/16
```

After the unit is active:

```sh
"$J41" migrate src41:expose41 qa42
juju show-application -m qa42:expose41 ubuntu-lite
juju add-unit -m qa42:expose41 ubuntu-lite
```

Migration completes, both exposure scopes retain their settings, and the
new unit becomes active. Create a separate 4.0 source, including duplicate
wildcard exposure through forced space removal:

```sh
"$J40" bootstrap lxd src40
"$J40" add-model -c src40 expose40
"$J40" deploy -m src40:expose40 ubuntu-lite
"$J40" add-space -m src40:expose40 qa-space
"$J40" add-space -m src40:expose40 qa-gone
"$J40" expose -m src40:expose40 ubuntu-lite \
  --to-spaces alpha,qa-gone --to-cidrs 10.0.0.0/24
"$J40" expose -m src40:expose40 ubuntu-lite --endpoints ubuntu \
  --to-spaces qa-space --to-cidrs 10.42.0.0/16
"$J40" remove-space -m src40:expose40 qa-gone --force -y
```

After the unit is active:

```sh
"$J40" migrate src40:expose40 qa42
juju show-application -m qa42:expose40 ubuntu-lite
juju add-unit -m qa42:expose40 ubuntu-lite
```

Migration completes; wildcard exposure contains alpha once and retains its
CIDR, endpoint exposure retains its space and CIDR, and the new unit becomes
active.

Destroy the dedicated controllers after verification:

```sh
juju destroy-controller qa42 --destroy-all-models --no-prompt
"$J41" destroy-controller src41 --destroy-all-models --no-prompt
"$J40" destroy-controller src40 --destroy-all-models --no-prompt
```

## Documentation changes

Forced space removal succeeds when exposure already includes alpha; no
CLI or API syntax changes.

## Links

Charm key prerequisite: juju/juju#23710.
Independent lookup-key guard: juju/juju#23724.
~Jira card: None.~
