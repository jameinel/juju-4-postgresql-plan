The branch has been rebuilt with signed commits; no PR has been opened.

1. Removed the root `AGENTS.md` addition from the direct-conversion commit.
   The checker package documentation and findings explain SQLite's
   first-appearance binding and the required numbering.
2. Replaced keyword selection with the requested syntactic sinks and
   package-local, fixed-point wrapper inference. Receiver types, package
   directories, and closure objects distinguish wrapper keys. Tests cover
   sink positions, Sqlair exclusions, wrappers of wrappers, collisions, and
   non-sink text. `querySecretBackend` forwards Sqlair statements, not raw
   database/sql queries, so it is not an explicit sink.
3. Numbered the benchmark's dynamic list and multirow insert placeholders by
   hand, preserving argument order and empty-input behavior. Dynamic query
   analysis and the optional `-unchecked` flag remain out of scope.
4. Added distinct-parameter versus visible-argument checks when there is no
   spread and the query contains `$N`. Prepared statements bind later;
   wrapper bind counts are checked only for demonstrated forwarding.
   Zero-placeholder counts are intentionally omitted: name-only selection
   also finds non-database `Query` and `Exec` methods. Detection of `?`
   remains enabled at recognized sinks.
5. Accept both directive spellings, require a reason and a standalone comment
   immediately before the call, and report unused or malformed directives.
   Comment positions, rather than raw preceding-line matching, locate them.
6. Added focused scanner, sink, wrapper, bind-count, directive, definition
   position, package isolation, and `testdata` tests.
7. Documented the PostgreSQL bracket, JSONB operator, and dollar-quote lexer
   limitations; this is not a PostgreSQL parser.
8. Ignore `$N` embedded in identifiers, skip `testdata`, and include the
   definition location for an identifier-resolved query. Keep `ast.Object`,
   as in txncheck. Per discussion, `?NNN` is still reported as anonymous and
   this limitation is documented.

The checker package carries the design rationale. With the user's agreement,
the nested `scripts/sqlplaceholdercheck/AGENTS.md` contains only maintenance
rules. The checker commit message was rewritten locally, rather than amending
the pushed branch without authorization.

Checker and benchmark tests passed with `-race` on SQLite; benchmark tests
also passed with `-race` and `-tags 'dqlite libsqlite3'` on real dqlite. A
31-second bounded real-dqlite race stress run completed 50 iterations without
failure before its expected timeout. Checker vet, scoped golangci-lint,
txncheck, gci, the full-tree checker scan, and the static-analysis linter
wrapper passed. A warm-cache `go run` scan took 2.63 seconds.
Benchmark-package `go vet` separately reports the
pre-existing unbuffered signal channel in `scripts/dqlite-bench/main.go:264`.
Full pre-check, PostgreSQL, controller QA, and CI were not run.
