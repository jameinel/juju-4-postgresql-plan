1. The checker now resolves promoted wrapper methods through same-package
   struct embeddings and aliases, including transitive embeddings. It respects
   shallower methods and fields and skips ambiguous promoted selections,
   instead of falling back to an unrelated method with the same name.
   Embedded types from other packages remain out of scope. Regression tests
   cover the embedded-suite pattern, collisions, shadowing and ambiguity.
2. Recognized unqualified `MakePatch` calls in package `schema`; tests cover
   these calls and non-schema and local-shadowing exclusions.
3. Removed the two assertions that expected zero-row inserts to return SQL
   errors. The benchmark code and its empty-input behavior are unchanged;
   the empty placeholder and update cases remain tested.
4. Wrapper inference now combines bind-count eligibility conservatively for
   multiple forwarding calls. Conflicting query-parameter indices make a
   wrapper ambiguous rather than allowing the last call to win; dependent
   inferences are recomputed. Tests cover both call orders and a conflict
   discovered through a later-inferred wrapper.
5. With the user's authorization, rebuilt the signed commits locally:
   reworded the benchmark commit with before-and-after context and reflowed
   the three other commit bodies.

The review's remote-head snapshot predates the previous push: before this
rewrite, both the local and verified remote head were `90a132aa58`. No PR
has been opened.

Checker and benchmark tests passed with `-race` on SQLite; benchmark tests
also passed with `-race` and `-tags 'dqlite libsqlite3'` on real dqlite.
A 31-second bounded real-dqlite race stress run completed 50 iterations
without failure before its expected timeout. Checker vet, scoped
golangci-lint, txncheck, gci, the full-tree checker scan, and the actual
static-analysis wrapper passed. A warm-cache scan took 2.80 seconds. Full
pre-check, PostgreSQL, controller QA, and CI were not run.
