Retry the Juju snap installation in the migration job when the Snap Store
connection fails. A transient connection reset can otherwise fail the job
before migration begins.

The store install is attempted at most three times, with 10- and 20-second
delays between attempts. Every failure is numbered in the log, and the job
still fails if the third attempt fails. The channel is passed as one shell
argument. The local-build path is unchanged.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [ ] ~Comments saying why design decisions were made~
- [ ] ~Go unit tests, with comments saying what you're testing~
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

In a checkout of this branch with `python3` and `yq` installed, exercise
the actual install loop with a mocked snap command and mocked sleeps:

```sh
python3 - <<'PY'
import subprocess

step = subprocess.check_output([
    "yq", "-r",
    '.jobs.migrate.steps[] | select(.name == "Install Juju ${{ matrix.channel }}") | .run',
    ".github/workflows/migrate.yml",
], text=True)
loop = step[step.index("for attempt"):].replace(
    "${{ matrix.channel }}", "3.6/edge")
mock = """
calls=0
sudo() {
  calls=$((calls + 1))
  [[ $# -eq 5 && $1 == snap && $2 == install && $3 == juju &&
     $4 == --channel && $5 == 3.6/edge ]] || return 99
  [[ $calls -eq $success ]]
}
sleep() { echo "sleep $1"; }
"""
for success in (2, 0):
    result = subprocess.run(
        ["bash", "-e", "-c", f"success={success}\n" + mock + loop],
        text=True, capture_output=True)
    print(f"success attempt {success or 'never'}: exit {result.returncode}")
    print(result.stdout, end="")
PY
```

The first case exits 0 after logging failure 1 and `sleep 10`. The second
exits 1 after logging failures 1, 2 and 3 and sleeps of 10 and 20 seconds.
No actual snap installation or migration is performed by this check.

## Documentation changes

~No user-facing documentation changes.~

## Links

~No issue or Jira card.~
