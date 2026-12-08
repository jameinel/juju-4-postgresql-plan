While doing scale testing, I discovered that the machine provisioner could
start a second instance for a machine whose first instance had already started
and been registered. The second attempt generated a new agent password and
stored it before calling StartInstance. The first instance's agent was then
rejected as unauthorized and exited, leaving the machine `down` while its
instance was running. On LXD, the second StartInstance also failed because the
instance name already existed. Providers that use unique instance names could
leak a duplicate instance.

The stale decision came from the order of two checks. `pendingOrDead`
classified a machine as pending from its instance ID while holding the
machines lock, then released the lock. `queueStartMachines` made the
distribution-group, provisioning-info and model-config API calls before it
checked `machinesStarting`. A start in progress registers its instance and
only then clears `machinesStarting`, under the write lock. If that happened
between the two checks, the stale pending result passed and queued another
start. This needs a machine-watcher event while the first start is in
progress, and API latency under load widens the window, so the failure was
intermittent.

`pendingOrDead` now skips a pending machine whose starting flag is set. It
checks the flag while still holding the lock used for classification, so
the flag and the instance ID read are consistent. Either the machine is
still starting and is skipped, or the start finished before classification
and the read sees the registered instance. Only the main loop queues
starts, so no new start can begin before `queueStartMachines`. This also
avoids provisioning-info lookups for machines that are already starting.
Dead machines are still classified while starting, so deferred stops
continue to work.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

The live race depends on timing. The regression test forces it
deterministically: the first start registers its instance during the
second event's instance ID lookup, and later lookups wait until the first
start has finished. Without the fix, the test fails with two
StartInstance calls and a changed password:

```sh
go test -race -count=1 -timeout 120s \
  -run 'TestProvisionerTaskSuite/TestStalePendingDoesNotStartRegisteredMachineAgain' \
  ./internal/provisionertask/
```

For a live check, bootstrap LXD from this branch. Then create models and
add machines immediately, so each machine is added while its model's
provisioner is starting:

```sh
juju bootstrap lxd prov-retry --build-agent
for i in $(seq 1 8); do
  (juju add-model "scale-$i" && juju add-machine -m "scale-$i" -n 2) &
done
wait
```

Every machine should reach `started`, with its agent connected:

```sh
for i in $(seq 1 8); do juju machines -m "scale-$i"; done
```

The model logs should contain no StartInstance "already exists" failures
and no unauthorized machine-agent logins:

```sh
for i in $(seq 1 8); do
  juju debug-log -m "scale-$i" --replay --no-tail \
    | grep -E 'already exists|unauthori'
done
```

## Documentation changes

None.

## Links

~**Issue:**~

~**Jira card:**~
