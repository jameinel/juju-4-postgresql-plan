## X1: controller and workload models

The controller schema test checks both models before and after the
controller row is inserted. Before insertion, both have a NULL controller
UUID and a false controller-model flag. After insertion, both have the
controller UUID, and only the controller model has the flag set.

The focused test and the full schema suite passed on SQLite and real
dqlite. As a negative check, changing the join to match the controller's
model made the test fail because the workload model lost its controller UUID.

## X2: functional QA

The PR description uses YAML status to inspect the machine and
unit running agent versions, and asks for the secret's application access
entry and view role. The schema test separately checks target versions.
Live QA has not been run.

## Compatibility

The PR description distinguishes the absence of a supported 4.2
in-place upgrade dependency from the separate reason this view-only change
requires no data transformation. The current-format round trip is not
evidence of a 4.1 migration or recovery exercise.
