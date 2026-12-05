# test(removal): simplify lifecycle assertions

Replace dynamically constructed `IN` queries in the removal cascade tests
with the existing unit and machine life-check helpers. This removes anonymous
`?` placeholders, which are not portable to PostgreSQL. Keep the nonempty
and distinct UUID requirements and the assertion that no units or machines
remain alive.

The helpers check each entity separately rather than reading all requested
entities in one aggregate query. This changes test code only.

Keep this rewrite separate from juju/juju#24051: unlike the mechanical
placeholder substitutions there, it changes the structure and number of
database reads and merits independent review.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [x] Comments saying why design decisions were made
- [x] Go unit tests, with comments saying what you're testing
- [ ] ~[Integration tests](https://github.com/juju/juju/tree/main/tests), with comments saying what you're testing~
- [ ] ~[doc.go](https://discourse.charmhub.io/t/readme-in-packages/451) added or updated in changed packages~

## QA steps

~Functional QA is not applicable: this changes test assertions only.~

## Documentation changes

~None.~

## Links

Related raw parameter replacements: juju/juju#24051.
