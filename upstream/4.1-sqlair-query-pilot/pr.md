# test(unitstate): use sqlair for secret fixtures

Use named SQLair bindings for representative secret fixture inserts and a
consumer lookup. Named values make the association between SQL parameters
and test data explicit instead of relying on positional arguments.

Add a small SQLair execution helper for fixture mutations. Keep the existing
raw SQL helper for queries where SQLair does not improve clarity. Preserve
the consumer lookup's no-row behavior and check missing and mismatched keys.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [ ] ~Comments saying why design decisions were made~
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

~Functional QA is not applicable: this changes test fixtures only and does
not change Juju's runtime behavior.~

To review the fixture shape, fetch the branch in a Juju checkout:

```sh
git fetch https://github.com/jameinel/juju.git 4.1-sqlair-query-pilot
git show FETCH_HEAD -- domain/unitstate/state/commithook_test.go \
  domain/unitstate/state/package_test.go
```

Verify that each named insert value corresponds to its SQL column, that
the consumer lookup checks both keys and preserves its missing-row result,
and that the raw fixture helper remains available.

## Documentation changes

~No user-facing documentation changes.~

## Links

Related numbered-placeholder proposal:
[juju/juju#24051](https://github.com/juju/juju/pull/24051).
