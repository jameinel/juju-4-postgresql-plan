# Replies to gfouillet's 2026-12-15 review

Each section is posted as a reply in the named inline thread. The heading is
not part of the reply.

## 1. Batch bind counts (r4932160032)

You're right that the count was wrong in both directions. Rather than count
per statement, 44216d4fb0 reports any multi-statement query that has
parameters, because `$1` doesn't mean the same thing everywhere. For
`INSERT INTO t VALUES ($1); INSERT INTO t VALUES ($1)`:

| Arguments | SQLite | dqlite | pgx default | pgx simple protocol |
|---|---|---|---|---|
| `11, 22` | 11, 22 | 11, 22 | error | error |
| `11` | error after inserting 11 | 11, NULL | error | 11, 11 |

SQLite and dqlite restart numbering in each statement and take the next unused
arguments, which I think is confusing to read as well. Numbering across the
batch (`$1; $2`) isn't a way out, since pgx rejects that by default too.

I found no calls in the tree that pass arguments to a batch, so the rule costs
nothing today. Batches without parameters are still accepted. The tests cover
both of your cases.

## 2. `tests/tmp.*` (r4932160052)

Fixed in 44216d4fb0. The walk skips `tests/tmp.*`, with a traversal test using
a stale Go file. This also affected fresh runs, because the Python lint copies
`scripts/` there before the Go lint runs.

## 3. Constants in sibling files (r4932160072)

Fixed in 44216d4fb0. Names the parser leaves unresolved are looked up among the
package's constants, so local shadowing still works. A constant declared more
than once, for example under different build tags, is treated as unresolved.

## 4. Aliased `schema.MakePatch` (r4932160089)

Done in 44216d4fb0. `MakePatch` is matched by the import path of
`core/database/schema`, so aliases are checked and unrelated packages named
`schema` are not.

## 5. Promoted helpers on local receivers (r4932160099)

I'd rather leave this one out. The gap is real, but I found only one such call
in the tree (`internal/worker/dbrepl/worker_test.go`), and its query is fine.
Handling `var s suite`, `s := &suite{}`, constructors and so on means
hand-writing more type inference. If we need that precision, I think moving the
checker to `go/types` would be the better route. 44216d4fb0 documents the
limitation in `doc.go`.

## 6. `*sql.Stmt` receivers (r4932160114)

This is a real false positive, but I'd rather document it than special-case it.
I found no code in the tree that executes a `*sql.Stmt`. Statements also
usually come from `stmt, err := db.Prepare(...)`, so excluding declared
`*sql.Stmt` receivers would miss the common case, and following the result of
`Prepare` needs dataflow analysis, which the checker deliberately avoids.

If one does appear, `// sqlplaceholdercheck:ignore <reason>` suppresses it.
44216d4fb0 adds this case to `doc.go`.

## 7. Complete parameter names (r4932160124)

Fixed in 44216d4fb0. The checker reads the whole parameter name and reports
anything other than `$N`, including `:name`, `@name` and `$1a`. The bind count
is skipped for those queries, since the name has to be fixed first. I found no
such names in the tree. The tests cover your examples.
