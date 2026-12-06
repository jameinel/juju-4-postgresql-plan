# Review: `scripts/sqlplaceholdercheck` (470220be6f), revision 2

Branch: `4.2-raw-sql-placeholders`
Commit: `feat(database): check raw sql placeholder ordering`

## Constraints for this revision

- Do not update `AGENTS.md`. The checker, its finding messages, and its
  package comment carry the rule.
- Do not trace dynamic query construction. Fix existing dynamic cases by hand.
- Select strings by where they are passed, using known SQL call sites, rather
  than by whether they start with `SELECT`.

## Summary of changes from revision 1

| Revision 1 item | Status |
| --- | --- |
| 1. Dynamic `?` in `dqlite-bench` | Fix by hand; drop the checker heuristic |
| 2. English-text false positives | Resolved by sink-based selection |
| 3. Sqlair exemption | Becomes required; see "Sinks" |
| 4. Ignore directive | Unchanged; drop the `AGENTS.md` part |
| 5. Tests | Retarget to sinks and wrappers |
| 6. PostgreSQL syntax | Unchanged |
| 7. Argument count | Promoted, because sinks locate arguments |
| `AGENTS.md` docs | Removed; also revert the branch's existing addition |

## Must fix

### 1. Remove the `AGENTS.md` change already on the branch

Commit `e16022ee3a` (`refactor(database): number raw sql parameters`) adds a
9-line "Raw SQL Parameters" section to `AGENTS.md`. Drop that hunk.

Move the useful content into the package comment of `main.go` and the finding
text. Static analysis is the only place a contributor will see the rule, so
the message must explain it, for example:

```
path:line:col: $2 appears before $1; SQLite binds $N parameters by first
appearance, so number them $1, $2, ... in order of appearance
(sqlplaceholdercheck)
path:line:col: anonymous ? placeholder; use $N numbered by first
appearance (sqlplaceholdercheck)
```

Also mention `// sqlplaceholdercheck:ignore <reason>` in the package comment.

### 2. Select queries by SQL call site, not by leading keyword

Replace "every string argument of every call that starts with a statement
keyword" with "the query argument of a known SQL sink or of a local wrapper
around one." This removes `statementStart`, `isStatement`, and the
English-text false positives, such as `fmt.Println("Select a cloud?")`.

#### Sinks

Without type information, match by method name and query-argument index:

| Method | Query index | Condition |
| --- | --- | --- |
| `Exec`, `Query`, `QueryRow` | 0 | selector call |
| `ExecContext`, `QueryContext`, `QueryRowContext` | 1 | selector call |
| `PrepareContext` | 1 | selector call |
| `Prepare` | 0 | exactly one argument |
| `schema.MakePatch` | 0 | explicit entry; stores the query in a struct |

Notes:

- Sqlair calls drop out without a special case. `tx.Query(ctx, stmt, ...)`
  passes a `*sqlair.Statement`, not a resolvable string. The one-argument
  rule excludes `st.Prepare(query, types...)` and
  `sqlair.Prepare(query, types...)`. Keep the `sqlair` package-alias
  exclusion as an additional guard for `sqlair.Prepare("...")` without type
  samples.
- `MustPrepare` is Sqlair-only and should not be a sink.
- Because the query position is known, the keyword gate is unnecessary.
  Every statically resolvable string at that position is SQL.

#### Local wrapper inference

Most test code passes queries through helpers. If the checker supports only
direct sinks, it misses about 1,000 helper call sites, including
`s.query`, `s.runQuery`, `execSQL`, `assertExecSQL`, `countRows`, `act`, and
`arrange`. A small syntactic pass recovers them without dataflow analysis:

1. A function, method, or closure is a wrapper at index `i` when its `string`
   parameter `i` is passed unchanged, as the same identifier, to the query
   position of a sink or another wrapper.
2. Repeat until no new wrappers are found. The current tree reaches a fixed
   point quickly.
3. Scope wrapper keys narrowly to avoid name collisions:
   - methods: package directory, receiver type, and method name;
   - functions: package directory and function name;
   - closures (`exec := func(query string, ...)`): the identifier's
     `ast.Object`, if the identifier is assigned once.
4. Do not infer wrappers across packages. Add the rare shared helper to the
   explicit sink table instead.

The collision rules are required, not optional. In a probe, keying by name
alone made `relation.query` resolve to indices 1 and 2 because
`watcherSuite.query(c, comment, query, ...)` and `baseRelationSuite.query`
share a name. The probe then treated unrelated `string` parameters as queries
in about 25 `add*` test helpers. Keying by package directory alone still
collides inside `domain/relation`, so methods need receiver keys.

Measured on the branch with a throwaway probe:

| Selection | Static query sites |
| --- | --- |
| Current keyword heuristic with `?` or `$` present | 5,912 |
| Direct sinks only | about 4,200 |
| Direct sinks plus package-scoped wrappers | 33 wrappers inferred |

The remaining sites that keyword selection finds and sink selection does not
are expected or fixable:

| Remaining category | Action |
| --- | --- |
| Sqlair `Prepare` and `MustPrepare`, about 2,400 sites | Correctly excluded |
| `fmt.Sprintf` templates, 23 sites | Dynamic and out of scope |
| `Errorf`, `Commentf`, and `Check` echoes of a query | Not sinks; dropping them removes duplicate reports |
| Closures such as `exec` (14) and `readCIDRs` (2) | Covered by closure rule 3 |
| `relation.act` and `relation.arrange` | Covered by receiver keying |
| `querySecretBackend`, 4 calls | Investigate; add to the explicit table if needed |

### 3. Fix the leftover `?` placeholders in `scripts/dqlite-bench/ops.go` by hand

These placeholders remain after `e16022ee3a`:

- line 43: `placeholders()` returns `"?"` joined by commas;
- line 59: `"(?, ?, ?)"` fragments for `INSERT INTO agent VALUES`;
- line 129: `"(?, ?)"` fragments joined the same way.

Generate `$N` with a running counter. The package comment should state that
queries assembled at runtime are not checked.

Optional: add a `-unchecked` flag, not used in CI, that lists sink calls whose
query is not statically resolvable. This gives a one-off audit list for
manual fixes without dynamic analysis. Non-test direct sinks with a
non-resolvable query are few, about 15 across the tree. Most are
parameterless `PRAGMA` or `SELECT COUNT(*) FROM %q` queries.

## Should fix

### 4. Argument count at sinks

With the query index known, the arguments after it are the bind arguments.
When the call has no `...` spread, report a mismatch between the visible
argument count and the number of distinct `$N` parameters. This check is cheap
and catches a related class of error that ordering checks cannot catch.

### 5. Ignore directive

This is unchanged from revision 1, except for the documentation location:

- Accept `//sqlplaceholdercheck:ignore <reason>` without a space, matching
  the Go directive convention.
- Report ignores that suppress nothing.
- Use `file.Comments` positions instead of `lines[line-2]`.
- Document the directive in the package comment, not in `AGENTS.md`.

### 6. Tests

Replace the keyword-oriented fixture cases with cases for the new decisions:

- each sink row, including one-argument `Prepare` and the excluded
  two-argument Sqlair-style `Prepare`;
- `tx.Query(ctx, stmt)` with a non-string `stmt`, which produces no finding;
- a method wrapper, a function wrapper, a closure wrapper, and a
  wrapper-of-wrapper;
- two methods with the same name on different receivers and different
  query indices;
- a non-sink call with SQL-like text, such as `fmt.Println("Select a?")`,
  which produces no finding;
- an argument-count mismatch with and without a `...` spread;
- ignore-directive cases from item 5.

Keep the existing `checkSQL` scanner table. It remains valid.

## Consider

### 7. PostgreSQL syntax (unchanged)

- `[` is treated as an identifier quote, so placeholders inside
  `ARRAY[$2, $1]` and `col[$2]` are skipped.
- JSONB `?`, `?|`, `?&` operators and `$$…$$` bodies are reported as
  anonymous placeholders.

At a minimum, document these limitations in the package comment.

### 8. Smaller items (unchanged)

- Report `?NNN` with a more accurate message than "anonymous".
- Require a non-identifier character before `$`, so `a$2` is not treated as a
  placeholder.
- Skip `testdata` directories during the walk.
- `ast.Object` is deprecated, but `txncheck` uses the same approach.
- When a query is resolved through an identifier, include its definition
  position in the finding.

## Where to record the design rationale

Put the rationale in the checker's Go package documentation, either in a
`doc.go` file or in the package comment of `main.go`. Cover these points:

- why SQLite binding by first appearance makes ordering matter;
- why the checker uses sinks and package-local wrappers instead of dataflow
  analysis;
- why `Prepare` is limited to one argument;
- why dynamic SQL is out of scope;
- the ignore-directive contract;
- the known PostgreSQL gaps.

Package documentation is meant for both humans and agents, appears in
`go doc`, and changes together with the code.

The root `AGENTS.md` (lines 10-17) explicitly supports a nested
`scripts/sqlplaceholdercheck/AGENTS.md`. The repository already has five
nested files, including `domain/removal/AGENTS.md` and
`internal/scriptlet/AGENTS.md`. They are short and contain imperative rules
for working inside that directory. A nested file applies only when someone
edits the checker. It does not reach authors of SQL in `domain/`, so it
cannot replace the finding messages.

If one is added, keep it to a few maintenance rules and link to the package
documentation for rationale. For example:

- Keep query selection sink-based.
- Extend the explicit sink table rather than adding dataflow analysis.
- Add a fixture for every new sink or exclusion.
- Do not weaken ignore-directive semantics.

Before adding it, confirm whether the request to avoid updating `AGENTS.md`
covered only the root file or every `AGENTS.md`.

## Commit message

Reword the body to remove the reliance on `AGENTS.md`:

```
feat(database): check raw sql placeholder ordering

Before this commit, nothing enforced numbering raw database/sql
parameters by first appearance, and SQLite silently binds
out-of-order $N names by first appearance rather than by number.

After this commit, static analysis runs sqlplaceholdercheck. It
inspects statically visible query strings passed to database/sql
query methods, schema.MakePatch, and local helpers that forward a
query parameter to them, and reports anonymous ? placeholders and
$N parameters that are skipped or out of first-appearance order.
Intentional exceptions use a `// sqlplaceholdercheck:ignore <reason>`
comment on the line before the call; the SQLite binding regression
test uses one.
```

## Verification used for this review

```
go test ./scripts/sqlplaceholdercheck/
go vet ./scripts/sqlplaceholdercheck/
go run ./scripts/sqlplaceholdercheck "$PWD"   # exit 0, ~2.5s
```

The sink and wrapper counts came from temporary probes outside the repository.
The probes reused `staticString` and `isStatement` from `main.go` and were then
deleted.
