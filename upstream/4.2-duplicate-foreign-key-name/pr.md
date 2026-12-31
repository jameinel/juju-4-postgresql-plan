# fix(schema): give remote consumer foreign keys distinct names

`application_remote_consumer.offer_connection_uuid` references both the
synthetic application and the offer connection, which share a UUID. Both
foreign keys were named `fk_offer_connection_uuid`. SQLite accepts the
duplicate, but standard SQL does not, and the name does not identify which
constraint is meant.

Rename the constraint that references `application` to
`fk_offer_connection_application_uuid`. Both foreign keys keep their columns,
targets and behavior. No other controller or model table repeats a constraint
name; a schema test checks this for both databases.

The change modifies a 4.2 base schema definition, not released 4.1 schema
files or the export format. No supported 4.2 in-place upgrade depends on this
definition. Cross-minor migration imports into a fresh destination database,
and no data transformation is needed.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc.
- [x] Comments saying why design decisions were made.
- [x] Go unit tests covering constraint names and both foreign keys.
- [ ] ~Integration tests in `tests/`~; the schema tests cover this change.
- [ ] ~`doc.go` changes~; schema evolution policy is unchanged.

## QA steps

This changes one constraint name and adds a schema assertion, so no bootstrap
is needed. Run the schema suites:

```sh
go test ./domain/schema -run 'TestModelSchemaSuite|TestControllerSchemaSuite' -count=1
```

Expect both suites to pass. To see the assertion catch the duplicate, rename
`fk_offer_connection_application_uuid` back to `fk_offer_connection_uuid` in
`domain/schema/model/sql/0034-cross-model-relation.sql` and rerun. Expect
`TestModelConstraintNamesUniquePerTable` to fail and name
`application_remote_consumer`.

## Documentation changes

None; the CLI and API behavior are unchanged.

## Links

~Issue and Jira card: none.~
