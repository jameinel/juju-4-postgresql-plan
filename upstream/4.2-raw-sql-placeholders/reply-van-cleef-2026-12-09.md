Thanks for the review.

1. `SliceToPlaceholder` now documents that its placeholders start at `$1` and
   that the slice values must be the initial bind arguments in order. Other
   placeholders can follow, provided they continue the numbering and their
   arguments follow the slice values.
2. Both insert loops now state the number of placeholders and arguments per
   row. The existing multirow tests exercise their binding.
3. Empty inserts retain their existing error behavior. Returning nil would be
   a behavior change outside this placeholder conversion's no-op scope.
4. The checker documentation now describes false positives from unrelated
   database-style method names. `PrepareContext` is restricted to two
   arguments, with coverage for the database/sql form and other arities.

The lifecycle helpers also perform different table-wide count assertions, so
only their per-UUID loops could be shared. I kept them explicit rather than
adding a generic helper. The dbrepl identifier interpolation predates this
change and remains outside this checker's scope. For ambiguous wrappers, the
checker recomputes inference excluding ambiguous wrappers rather than
discarding all inferred wrappers.

The related 4.1 review noted five dynamic queries with `?`; the 4.2 branch
already numbers all five. The binding regression now explicitly explains
its deliberate out-of-order example. The checker package comment was moved
to `doc.go` to address the CI documentation failure.

The checker and benchmark race tests, SQLite and real-dqlite binding
regression, documentation check, scoped golangci-lint, txncheck and full-tree
placeholder scan passed locally. The previous PR CI also reports controller
bootstrap failures; their cause remains unconfirmed and functional controller
QA has not been completed.
