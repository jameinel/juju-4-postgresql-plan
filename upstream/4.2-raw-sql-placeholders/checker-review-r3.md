# Re-review: `scripts/sqlplaceholdercheck`, revision 3

Branch: `4.2-raw-sql-placeholders`
Local head: `90a132aa58`
Base: `28aeff9d70`
Pushed head: `470220be6f`
Previous review: [checker-review.md](checker-review.md)
Reply: [reply-checker-review.md](reply-checker-review.md)

The local branch was rebuilt and diverges from the pushed branch. Publishing
it requires a force push, which has not been approved.

## Verdict

Revision 2's recommendations are mostly implemented:

- The root `AGENTS.md` change is gone.
- Query selection is sink-based, with package-local wrapper inference.
- The benchmark placeholders are fixed by hand and covered by tests.
- Bind-count checks, directive handling, definition positions, `testdata`
  skipping, and PostgreSQL limitation notes are present.
- The nested `AGENTS.md` contains only maintenance rules.

Tests, `go vet`, and the full-tree scan pass. The scan exits 0 in 2.5s.

One coverage regression should be fixed before publishing. The other items
are minor.

## Should fix

### 1. Helpers inherited from embedded suites are not recognized

`callSink` looks up a method wrapper by the receiver's declared type.
Repository test suites usually define SQL helpers on an embedded base suite
and call them from another suite's methods. For example,
`addRelationSuite` embeds `baseRelationSuite`, which defines `query`. The
call `s.query(c, ...)` looks up `{addRelationSuite, query}`, finds nothing,
and checks nothing.

Reproduction: copy `domain/relation/state/*.go` to a temporary directory.
Insert `s.query(c, "SELECT ?", 1)` at `relation_test.go:1126`, inside an
`addRelationSuite` method. Then run the checker on that directory. It exits
0 with no findings.

A probe over the tree used the same wrapper inference to count calls to an
inferred wrapper method name with a static string at the wrapper's query
index:

| Result | Calls |
| --- | --- |
| Recognized | 446 |
| Missed because of a receiver-type mismatch | 455 |

The first misses are in `domain/crossmodelrelation/state/model/` tests.

The reply says receiver types distinguish wrapper keys. That is correct for
collisions, but it also drops inherited helpers. Revision 2 called for
receiver keys only to resolve collisions.

Suggested fix: when the exact `{receiver, name}` lookup fails, fall back to
the package's method wrappers with that name if they all agree on `sink`
index and count. This needs no type information or embedding resolution. In
the probe, it recovered all 455 calls. Only one package and name had a
conflict, `domain/relation` with `query`, and none of the 455 misses were
there.

An alternative is to resolve same-package embedded fields syntactically from
struct declarations. This is more precise but needs more code, and it still
cannot resolve embedded types from other packages.

Add a `TestWrappers` fixture with a method helper on an embedded base type
called through the outer type's receiver. Add the ambiguous same-name case
with no fallback. Mention inherited helpers in the package comment if any
limitation remains.

## Minor

### 2. Unqualified `MakePatch`

`schema.MakePatch` is recognized only when it is qualified as `schema`. Calls
inside `package schema`, such as `core/database/schema/schema_test.go` (30
calls) and `query_test.go`, use `MakePatch(...)` unqualified and are skipped.
None currently contain placeholders, so this is low impact. Either match the
unqualified identifier when the file's package is `schema`, or document the
limitation.

### 3. The benchmark test asserts an SQL error

`scripts/dqlite-bench/ops_test.go` `TestEmptyInputs` asserts that
`seedModelAgents(0)` and `generateAgentEvents(0)` return errors. Those errors
come from emitting `INSERT INTO ... VALUES` with no rows. The reply calls this
"preserving existing empty-input behavior". The test records a pre-existing
syntax error as expected behavior. Either drop those two assertions and
keep the `SliceToPlaceholder` and `updateModelAgentStatus(0, …)` checks, or
add a comment saying the error is pre-existing and not a contract.

### 4. Last write wins during wrapper inference

`checkPackage` assigns `wrappers[candidate.key]` for every matching forwarding
call in the candidate body. The last match in AST order wins. This is harmless
today, but break after the first match, or merge `count` with `&&`, to make
the rule explicit.

### 5. Commit message for `90a132aa58`

The body is a single unwrapped line and does not describe before and after
behavior. Suggested body:

```
refactor(database): number benchmark sql parameters

Before this commit, dqlite-bench assembled multirow inserts and IN
lists from anonymous ? placeholders.

After this commit, the generated placeholders are $N numbered by first
appearance, in the same order as the bound arguments. Tests cover the
multirow insert, update and event paths on dqlite.
```

Commits `890e8d978a`, `b096005423`, and `6609e19318` also have bodies on one
long line. They predate this review, so reflow them while the branch is being
rebuilt anyway.

## Verified

```
go test -count=1 ./scripts/sqlplaceholdercheck/ ./scripts/dqlite-bench/
go vet ./scripts/sqlplaceholdercheck/
go run ./scripts/sqlplaceholdercheck "$PWD"   # exit 0, ~2.5s
```

The embedded-helper reproduction and the 446/455 counts came from temporary
copies outside the repository, which were deleted. Item 1 does not change any
other revision 2 recommendation.
