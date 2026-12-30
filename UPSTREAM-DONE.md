# Upstream work completed and rationale

This records implemented upstream work, decisions and validation, including
changes still in review. **Implemented is not landed or reintegrated.**
The landed/in-review inventories began with a 2026-11-05 GitHub snapshot;
dated landing entries record subsequent verified merges. Validation and publication
narratives retain their recorded dates and revisions; they are not new
checks of the latest heads.

- [UPSTREAM-PLAN.md](UPSTREAM-PLAN.md): remaining work and acceptance checks.
- [UPSTREAM-FIXES.md](UPSTREAM-FIXES.md): finding register, source provenance,
  current upstream disposition and eventual PoC reconciliation evidence.
- [UPSTREAM-INTEGRATION.md](UPSTREAM-INTEGRATION.md): reusable reintegration
  procedure. Landing upstream does not establish PoC reconciliation.

The coordinator maintains this completed-work summary. New execution history,
decisions, validation and pending actions belong in each branch's linked
`status.md`; finding mappings and PoC reconciliation remain in the register.
Historical heads and test runs do not establish coverage of later revisions.

For new work, use the plan's
[SQL/schema acceptance contract](UPSTREAM-PLAN.md#purpose-and-sqlschema-acceptance)
(D55), not a historical implementation as a prescribed design. Legitimate
representation conversions remain valid: U3 stores the full unsigned
64-bit node-ID range as decimal text, which a signed SQLite integer cannot
represent. That is distinct from U21's landed correction of integer
relation-key storage; not every Go numeric type implies an integer column.

## D55 merged implementation assessment (2026-11-06)

Design-alignment review against upstream `148e09f015` and the actual merged
SQL/schema changes, with GitHub merge states checked on 2026-11-06.
This did not rerun tests, functional QA or CI, and is not a full bug audit.
Current merge holds and follow-ups are in
[UPSTREAM-PLAN.md](UPSTREAM-PLAN.md#open-pull-requests); the
[archived review](history/upstream-plan-2026-12-29.md#d55-implementation-review-2026-11-06)
has the November assessment of the branches that were open then.

| Merged branch / PR | D55 assessment / follow-up advice |
|---|---|
| [`4.1-sqlite-integers`](upstream/4.1-sqlite-integers/status.md), #23680 (U1/U2/U12) | Aligned: correct grouping at application level and change incorrectly declared lookup/FK IDs to INT. Legacy parsing belongs at import. No D55-driven follow-up indicated. |
| [`4.1-binary-key-columns`](upstream/4.1-binary-key-columns/status.md), #23682 (U8) | Aligned: raw key bytes become BLOBs and the obsolete TEXT storage exceptions are removed. Matching export/recovery changes are necessary, not a workaround for the old schema. No D55-driven follow-up indicated. |
| [`4.1-removal-force-boolean`](upstream/4.1-removal-force-boolean/status.md), #23690 (U9) | Aligned: BOOLEAN storage, bool exports and validated legacy 0/1 import conversion. Do not undo this by converting normal writes to integers. |
| [`4.1-controller-node-id-text`](upstream/4.1-controller-node-id-text/status.md), #23685 (U3/U5) | Aligned exception: dqlite node IDs span uint64, beyond signed SQLite integers. Decimal TEXT is intentional storage; formatting it at the boundary is correct. Do not propose an INT-schema follow-up based on U21's different domain contract. |
| [`4.1-keymanager-insert-id`](upstream/4.1-keymanager-insert-id/status.md), #23684 (U13) | Aligned: tie the ID to the actual insert and reject an unknown algorithm instead of trusting stale LastInsertId state. A follow-up is reasonable and already open as #23756 for the separate dqlite RETURNING error-response defect. Keep the original correctness guard. |
| [`4.1-lease-migration-tests`](upstream/4.1-lease-migration-tests/status.md), #23686 (U4) | The silent setup-error defect is fixed, but the merged helper still uses `datetime('now', ?)` with SQLite modifiers. It does not bind computed timestamps as earlier documentation claimed. An independent fixture-portability follow-up is [queued at low priority](upstream/lease-migration-fixture-timestamps/status.md#todo-lease-migration-fixture-timestamps-low-priority); no storage-type rewrite is indicated. |
| [`4.1-changestream-latest-row`](upstream/4.1-changestream-latest-row/status.md), #23691; `4.1-dbrepl-latest-row`, #23730; `4.1-local-secret-revisions`, #23720 | Aligned: explicit latest-ID/revision selection and joins/filters replace bare aggregate columns. No D55-driven redo. U19's other secret queries remain separate work; #23720 did not claim to fix them all. |
| [`4.1-objectstore-conflicts`](upstream/4.1-objectstore-conflicts/status.md), #23694; `4.1-agentbinary-conflict`, #23728 | Aligned: SQL resolves intended uniqueness conflicts without continuing after a statement error. UUID/content conflicts and immutable registrations retain their domain meanings. Shared helper/refactoring and error mapping do not substitute for the SQL fix. |
| [`4.1-blockcommand-order`](upstream/4.1-blockcommand-order/status.md), #23692 | Aligned: explicit block-type ordering replaces implicit rowid ordering. This is the agreed ordering change, not a conversion workaround. |
| [`4.1-sql-standard-syntax`](upstream/4.1-sql-standard-syntax/status.md), #23695; `4.1-sql-test-literals`, #23696 | Aligned: equality/join formulation and literal quoting are fixed in SQL itself, including production paths. No D55-driven follow-up indicated. |
| [`4.1-dbaccessor-pool-cleanup`](upstream/4.1-dbaccessor-pool-cleanup/status.md), #23726 (U14) | Separate resource-ownership defect, not an SQL/schema concern. No D55-driven rework or follow-up indicated. |

Do not generalize this assessment into PostgreSQL acceptance, current QA
completion, or permission to change merged representations without a
separately demonstrated defect.

## Landed upstream fixes

Every landing below is in upstream `main` at `a6056f4a69` (checked
2026-12-29). The
[4.2 move](MIGRATION-4.2.md) says which ones the PoC base lacks and what
happens to the matching PoC commits.

### Landings observed 2026-12-29

Both merged to 4.1 after v4.1.0 was tagged and are in `main`. Neither
changes the schema. Merging does not show that the live QA listed in the
branch records was run.

| Branch / PR | Landing and follow-up |
|---|---|
| [`4.1-ssh-host-key-conflict`](upstream/4.1-ssh-host-key-conflict/status.md), [juju/juju#23807](https://github.com/juju/juju/pull/23807) (U24) | 2026-12-18, head `b2c4c9198919195e76a90d38f0882c0c300beefb`, merge `c72bbc28a7853955b3a7cc65d2df45381a2b46e7`. Resolve the machine and unit host-key conflict in SQL and keep the first persisted key. Live QA, including Kubernetes, has no recorded run. |
| [`4.1-controllerupgrader-stream-result`](upstream/4.1-controllerupgrader-stream-result/status.md), [juju/juju#23806](https://github.com/juju/juju/pull/23806) (U25) | 2026-12-18, head `23034abf0e303a197fd519e90327a1f66fc77d35`, merge `da050962b3d1da19a5b9241fd10fe79431ea211c`. Stop projecting the caller's stream into result rows; keep the model's same-transaction stream check. Live upgrade QA has no recorded run. |

### Landing observed 2026-12-17

[`4.1-controller-presence-test`](upstream/4.1-controller-presence-test/status.md),
[#23885](https://github.com/juju/juju/pull/23885), merged on 2026-12-15
at head `66aef8c256bf5af9e7b29ac67aff0791bca75772`, merge
`0ce1fd39c3760b84f3675e62009536e8635965e3`. The test-only fix uses a
closed broken-connection channel and a worker-action barrier to synchronize
the immediate-break assertion. The owner-held record and reservation remain
unchanged; no PoC reconciliation is claimed.

### Landing observed 2026-12-12

[`4.1-x16-grouped-columns`](upstream/4.1-x16-grouped-columns/status.md),
[#23784](https://github.com/juju/juju/pull/23784), merged on 2026-12-11
at head `a18cbce1efc1f42a198a2995e41186d8a9879e9a`, merge
`463510a07e0eaae79badc8e53e0e97192316e0dc`. Its grouped-column
correction preserves multiple CA certificates in both consumers; compare
the landed result with the PoC before claiming reconciliation. Recorded
live multi-certificate QA predates the final head; automated end-to-end
coverage remains separate. The owner-held record and reservation were
not changed.

### Landings observed 2026-12-09

These are upstream landings, not proof of functional QA or PoC integration.
Owner-held records and reservations were not changed.

| Branch / PR | Landing and follow-up |
|---|---|
| [`4.1-drop-iif`](upstream/4.1-drop-iif/status.md), [#23751](https://github.com/juju/juju/pull/23751) | 2026-12-09, head `fcec930751a357aa60f4c415e63d1bad9f446760`, merge `bd69bd4fa3618864110a7da7e125927faa42a216`. Replace redundant IIFs with null predicates; compare with the PoC, assess mainline propagation and retain unverified migration/controller QA. |
| [`4.1-dqlite-nullable-boolean`](upstream/4.1-dqlite-nullable-boolean/status.md), [#23759](https://github.com/juju/juju/pull/23759) | 2026-12-08, head `94a4cd4261c7acb0beefeedb3a02f664f0e4cfcc`, merge `6b1b147a25f1bc169df6139356b91edd4d21e3d4`. Restore logging and machine packages to real-dqlite CI; casts and sentinel are not in the final diff. Remaining nullable/export work is separate. |
| [`4.1-lease-migration-timestamps`](upstream/4.1-lease-migration-timestamps/status.md), [#23884](https://github.com/juju/juju/pull/23884) | 2026-12-09, head `d7e0000217c4c9f962827f92a5225baaec9a7253`, merge `0e4ceafc6197b367803747f4c448ebf55fd36c79`. Bind migration fixture timestamps; compare with the PoC. Production lease expiry is separate. |
| [`4.1-raw-sql-placeholders-indirect`](upstream/4.1-raw-sql-placeholders-indirect/status.md), [#24052](https://github.com/juju/juju/pull/24052) | 2026-12-09, head `4b3d8ea9094257afa9fd74a9f5ca2ee1d00eb87b`, merge `acfa3494a5dac0dabc594e3ac1d8afd776e049be`. Rewrite removal lifecycle test assertions; compare the landed result with the PoC's local implementation. |
| [`4.0-machine-provisioner-retry`](upstream/4.0-machine-provisioner-retry/status.md), [#24084](https://github.com/juju/juju/pull/24084) | 2026-12-09, head `ebd7369a1a0ec513b0e6a09f3be93be94b00c087`, merge `f677af2ade1b7e589c458f80d06c4d6bed25f704`. Avoid duplicate starts for machines already starting; verify 4.1 merge-forward and retain unrun live LXD QA. |

The assigned Copilot migration CI branch
[`copilot/fix-github-actions-migrate-job`](upstream/4.1-migration-snap-retry/status.md),
[#23764](https://github.com/juju/juju/pull/23764), merged 2026-12-04 as
`4560a88a2ed5d5f0c652e84a0b2ca84bbcb83101`, final head
`07213864fc7cca77bf3d749571921346d4dd8725`. It retries the Juju snap
installation up to three times in the migration job; the local validation
used mocked commands, not a live migration or Snap Store retry. The
owner-held record retains its pre-merge snapshot.

| Branch / PR | Finding | Work and rationale |
|---|---|---|
| [`4.1-sqlite-integers`](upstream/4.1-sqlite-integers/status.md), #23680 | U1/U2/U12 | Correct application unit counts and integer lookup/relation-status declarations. SQLite coercion hid mismatched TEXT IDs; legacy string IDs are converted and exports use integer types. |
| [`4.1-binary-key-columns`](upstream/4.1-binary-key-columns/status.md), #23682 | U8 | Store activation, bakery and macaroon root keys as BLOBs, with matching export/recovery and legacy compatibility. Raw random bytes are not text. |
| [`4.1-model-config-precedence`](upstream/4.1-model-config-precedence/status.md), [#23683](https://github.com/juju/juju/pull/23683) | U7 | Filter imported competing agent keys and exclude them from config rows so authoritative agent values win. Merged 2026-11-19 as `59dcd6d951814fa098a11ca3be103314bb6894e8`, final head `f50dfe4257d1627711ab6f65ce013b4504f3af5c`; compare with the PoC equivalent before reconciliation. |
| [`4.1-nullable-primary-keys`](upstream/4.1-nullable-primary-keys/status.md), [#23710](https://github.com/juju/juju/pull/23710) | U15, charm | Require mount keys and key manifest bases by position. Merged 2026-11-27 as `f5da06da5d35da70c589b4211daca62148763807`, final head `838abf41ea3645d211f566de6d85cf8c640a3908`; compare the PoC cherry-pick and retain the separate exposure fix. |
| [`4.1-unitstate-relation-key`](upstream/4.1-unitstate-relation-key/status.md), [#23769](https://github.com/juju/juju/pull/23769) | U21 | Store relation keys as integers and convert legacy text on import. Merged 2026-11-30 as `e101c644364a9eabdff3699eb8db344c8d79f9b3`, final head `d41e793fe4612c5e6eb94151ffe943ca3835d019`; reconcile the PoC text workaround and assess mainline propagation. |
| [`4.1-keymanager-insert-id`](upstream/4.1-keymanager-insert-id/status.md), #23684 | U13 | Obtain the key ID from the inserted row. A zero-row insert for an unknown algorithm must not reuse a prior `LastInsertId` and associate an unrelated key. |
| [`4.1-controller-node-id-text`](upstream/4.1-controller-node-id-text/status.md), #23685 | U3/U5 | Bind decimal text to the TEXT node-ID column, including high-bit and max-uint64 values; correct changestream and upgrade fixtures. Do not narrow IDs to signed INT. |
| [`4.1-lease-migration-tests`](upstream/4.1-lease-migration-tests/status.md), #23686 | U4 | Assert seed success and seed held/expired leases with SQLite datetime expressions so tests exercise actual rows rather than silently passing on empty setup. Computed timestamp binding remains a possible separate portability follow-up, not part of the merged implementation. |
| [`4.1-operation-query-portability`](upstream/4.1-operation-query-portability/status.md), [#23693](https://github.com/juju/juju/pull/23693) | X34/X33 | Portable boolean filters and static pruning-size estimates, with NULL values counted as zero and object-store content included. Merged 2026-11-24 as `214c2d2f9876a18891c64b062f6c7a261bb1f0cc`, final head `9b2e784d3c01bf5151f141767f52840646af80da`; PoC comparison and reconciliation remain pending. |
| [`4.1-cmr-ingress-order`](upstream/4.1-cmr-ingress-order/status.md), [#23805](https://github.com/juju/juju/pull/23805) | X17 | Explicit lexical CIDR ordering for ingress and egress getters. Merged 2026-11-23 as `286d49b4cf43e543f03b6d1ab4af6c0b27d67b08`, final head `78739d283b8d27eb14f4738ce499395dd54c705b`; compare with the PoC before reconciliation. |
| [`4.1-removal-force-boolean`](upstream/4.1-removal-force-boolean/status.md), #23690 | U9 | Match boolean writers/readers with BOOLEAN storage and bool exports; convert legacy 0/1 and reject other integers. |
| [`4.1-changestream-latest-row`](upstream/4.1-changestream-latest-row/status.md), #23691 | X16 | Explicitly select the latest change ID and join to its row, avoiding ungrouped columns beside MAX. This does not fix the separate dbrepl query. |
| [`4.1-dbrepl-latest-row`](upstream/4.1-dbrepl-latest-row/status.md), [#23730](https://github.com/juju/juju/pull/23730) | X16 | Apply explicit latest-ID selection and row join-back to the separate dbrepl change-stream query, preserving grouping, bounds, ordering and displayed fields. Merged 2026-11-04. |
| [`4.1-dbrepl-output`](upstream/4.1-dbrepl-output/status.md), [#23757](https://github.com/juju/juju/pull/23757) | X16 follow-up | Share change-log/change-stream rendering without changing either query or output. Merged 2026-11-09. |
| [`4.1-local-secret-revisions`](upstream/4.1-local-secret-revisions/status.md), [#23720](https://github.com/juju/juju/pull/23720) | U11 follow-up | Independently select latest local consumed-secret revisions in two query methods, with empty/multiple-secret/query-round-trip regressions and redundant deduplication removed. Merged 2026-11-04; the five-query latest-revision task remains separate. |
| [`4.1-dbaccessor-pool-cleanup`](upstream/4.1-dbaccessor-pool-cleanup/status.md), [#23726](https://github.com/juju/juju/pull/23726) | U14 | Close unretained pools on setup and reopen failures while preserving caller/worker ownership of retained pools. Merged 2026-11-04. |
| [`4.1-cte-membership-subqueries`](upstream/4.1-cte-membership-subqueries/status.md), [#23750](https://github.com/juju/juju/pull/23750) | X24 | Replace eleven SQLite membership shorthands with explicit single-column subqueries, preserving scoped behavior. Merged 2026-11-13 as `20a76d44fe97e2f9b5a1c5bcf01d9b2cf19d60d1`, final head `67daa565a6`; author reported real-dqlite follow-up validation and manual QA. PoC reconciliation is pending. |
| [`4.1-lease-pin-conflict`](upstream/4.1-lease-pin-conflict/status.md), [#23729](https://github.com/juju/juju/pull/23729) | X18 | Resolve lease/entity pin conflicts in SQL, preserving repeated-pin and missing-lease behavior. Merged 2026-11-16 as `f9ddbaee6b90b8d67f84535b67f7fb2b32d5d0f5`, final head `c55d5839e5516157d5017b66ece7655861f2b61e`; PoC comparison and reconciliation remain pending. |
| [`4.1-sequence-upsert-target`](upstream/4.1-sequence-upsert-target/status.md), [#23731](https://github.com/juju/juju/pull/23731) | X3/X4 | Target namespace conflicts explicitly and qualify the stored value; use a checked upsert and same-transaction lookup to preserve retryable errors. Merged 2026-11-18 as `31e6c07744f9678b705a85b966210f79d6e92dd7`, final head `e63bb20830acd2059ec335e29d4be069d950d748`; PoC comparison and reconciliation remain pending. |
| [`4.1-controller-export-null`](upstream/4.1-controller-export-null/status.md), [#23765](https://github.com/juju/juju/pull/23765) | Controller backup NULL fidelity | Preserve nullable Boolean and timestamp export values without changing the backup format. Merged 2026-11-14 as `d0876dfe9ad11a760223252f45f0f0fc3c174457`, final head `3b733c237bc98f8669307dae42091469c579542d`; revisit the markers with the dqlite dependency fix. |
| [`4.1-boolean-and-aggregate-literals`](upstream/4.1-boolean-and-aggregate-literals/status.md), [#23809](https://github.com/juju/juju/pull/23809) | U20 | Correct Boolean predicates and select the machine instance ID directly. Merged 2026-11-16 as `13e2e9c7a358385b3e49c878ff873fc58ad7e116`, final head `039998905e18a9d414e2a36e13128eb0aaad7a02`; PoC comparison and reconciliation remain pending. |
| [`4.1-agentbinary-conflict`](upstream/4.1-agentbinary-conflict/status.md), [#23728](https://github.com/juju/juju/pull/23728) | U16/X18 | Use `ON CONFLICT (version, architecture_id) DO NOTHING` and compare retained registration in both databases, preserving idempotency, immutability and transaction usability. Merged 2026-11-06. |
| [`4.1-lxd-default-bases`](upstream/4.1-lxd-default-bases/status.md), [#23756](https://github.com/juju/juju/pull/23756) | U13 follow-up, test diagnostics and dqlite CI | Preserve SSH-key setup diagnostics and failure status; avoid corrupted retryable dqlite `RETURNING` errors in keymanager, with a sentinel and broader real-dqlite CI. Merged 2026-11-11. |
| `4.1-into-4.2`, [#23775](https://github.com/juju/juju/pull/23775) | Mainline integration | Merge the recorded 4.1 source into main; merged 2026-11-10. Later 4.1 commits and mainline `IIF` cleanup remain separate follow-ups. |
| [`4.1-blockcommand-order`](upstream/4.1-blockcommand-order/status.md), #23692 | U10/X31 | Replace implicit rowid order with explicit block-type order. This is an agreed observable ordering change, not a syntax-only rewrite. |
| [`4.1-objectstore-conflicts`](upstream/4.1-objectstore-conflicts/status.md), #23694 | X36 | Use one conflict clause and distinguish UUID reuse from content already stored; details below. |
| [`4.1-sql-standard-syntax`](upstream/4.1-sql-standard-syntax/status.md), #23695 | X37/X38 | Standard equality and an explicit CROSS JOIN to the one-row fulfilment aggregate. Cover unused/shared-key deletion and zero-fulfilment detach info. A third commit changes storage lifecycle trigger equality. |
| [`4.1-sql-test-literals`](upstream/4.1-sql-test-literals/status.md), #23696 | U6 | Replace double-quoted string literals in fixtures and production SQL with standard single-quoted strings, preserving meaning. |

PR #23680 merged on 2026-10-30 at head `0e9be8ddd7`. Its review follow-up
added full-row conversion coverage, invalid-ID classification, explicit
view row counts and schema-evolution documentation. Race tests, 52 stress
iterations and targeted lint passed; live QA was not run. Details:
[integer review evidence](upstream/4.1-sqlite-integers/reply-review.md).

PR #23691 merged on 2026-10-30 as `ece31c289c6a`; PR #23694 merged that day
as `75ddfcbaf0b3`. Other landed heads and historical source mappings remain
in [the register](UPSTREAM-FIXES.md#upstream-review-status).

PR [#23730](https://github.com/juju/juju/pull/23730) merged on 2026-11-04
as `f7b596bf5cb9b51aa44ec000d09b9f495aac29ad`, at head `49a1bdf808`.
The latest-row SQL task is complete. The separate duplicated-output
refactor subsequently landed in #23757. No PoC integration was performed;
dbrepl remains outside the PostgreSQL PoC scope.

PR [#23720](https://github.com/juju/juju/pull/23720) merged on 2026-11-04
as `edb2aef5b9f1e4cf7c5ceb890fd137d922048c30`, at head `ee07d7ccb5`.
PR [#23726](https://github.com/juju/juju/pull/23726) merged that day
as `5259edff4329ca4a1de80d77e0d614b832d4ad72`, at head `ee55bab5f4`.
Both tasks are complete upstream and were reconciled into the PoC on
2026-11-05 against base `5259edff43`, with default-backend validation only.
PostgreSQL validation remains outstanding; see
[the reconciliation record](history/upstream-fixes-2026-12-29.md#poc-reconciliation-onto-5259edff43-2026-11-05).

PR [#23728](https://github.com/juju/juju/pull/23728) merged on 2026-11-06
as `32be283d029d39e83027487899add9b94c426f86`, at head `2618d146da`.
Its final follow-up shares registration state between the model and
controller implementations. The earlier PoC cherry-picks were replaced by
the merged implementation in the 2026-11-11 rebase; validation remains
incomplete, as recorded in UPSTREAM-FIXES.md.

The equality change to the storage lifecycle triggers changes the schema
patch hash: model databases created by an earlier 4.1 beta fail that hash
check. Released 4.0.15 DDL is unchanged. Do not describe this as preserving
all earlier-beta database compatibility.

## 4.1 to main integration

See the [branch record](upstream/4.1-into-4.2/status.md#41-to-main-integration).

## LXD diagnostics and keymanager retryability

See the [branch record](upstream/4.1-lxd-default-bases/status.md#lxd-diagnostics-and-keymanager-retryability).

## Dbrepl output refactor

See the [branch record](upstream/4.1-dbrepl-output/status.md#dbrepl-output-refactor).

## Landed dependency follow-up (2026-11-09)

See the [branch record](upstream/dqlite-returning-errors/status.md#landed-dependency-follow-up-2026-11-09).

## Implemented upstream, still in review

All three target `main`.

| Branch / PR | Finding | Implemented scope and rationale |
|---|---|---|
| [`4.2-crossmodel-secret-revisions`](upstream/4.1-crossmodel-secret-revisions/status.md), [juju/juju#24161](https://github.com/juju/juju/pull/24161) | U11 | Any remote unit behind makes a secret reportable; return its latest revision once through indexed offer connections. Tracking uniqueness and upserts are scoped by `(offer_connection_uuid, secret_id, unit_name)`; synthetic-unit cleanup uses one CTE-backed DELETE. |
| [`4.1-application-exposure-scope`](upstream/4.1-application-exposure-scope/status.md), #23723 | U15, exposure | Separate application-wide wildcard exposure from endpoint-specific rows and require endpoint IDs in endpoint tables. |
| [`4.1-lookup-key-not-null`](upstream/4.1-lookup-key-not-null/status.md), #23724 | U17 | Explicitly require INT lookup keys and reject absent payload IDs rather than silently treating them as valid zero IDs. |

Remaining review actions belong in branch records, with coordinator summaries
in the dashboard. GitHub is the source of truth for live review, CI and merge
status.

## Closed without merging

- [`4.1-sqlair-query-pilot`](upstream/4.1-sqlair-query-pilot/status.md),
  [juju/juju#24053](https://github.com/juju/juju/pull/24053), closed on
  2026-12-29. It tried SQLair named bindings in three test queries that
  [juju/juju#24054](https://github.com/juju/juju/pull/24054) already numbers.
- [`4.1-crossmodel-secret-revisions`](upstream/4.1-crossmodel-secret-revisions/status.md),
  [juju/juju#23688](https://github.com/juju/juju/pull/23688), closed on
  2026-12-17 and replaced on `main` by
  [juju/juju#24161](https://github.com/juju/juju/pull/24161), because the
  change alters a schema that 4.1.0 has released.
- [`4.1-raw-sql-placeholders`](upstream/4.1-raw-sql-placeholders/status.md),
  [#24051](https://github.com/juju/juju/pull/24051), closed on 2026-12-11
  in favor of the separate 4.2 proposal
  [#24054](https://github.com/juju/juju/pull/24054). The owner-held record
  and reservation remain unchanged.
- [`4.1-schema-dependency-order`](upstream/4.1-schema-dependency-order/status.md),
  [#23890](https://github.com/juju/juju/pull/23890), closed on 2026-12-04
  in favor of combined ordering and layout in
  [#23907](https://github.com/juju/juju/pull/23907).
- [`4.1-pr-description-guidance`](upstream/4.1-pr-description-guidance/status.md),
  [#23755](https://github.com/juju/juju/pull/23755), closed on 2026-12-03.
  The team decided not to make the proposed guidance changes at this time.

## Sequence allocation and review follow-ups

See the [branch record](upstream/4.1-sequence-upsert-target/status.md#sequence-allocation-and-review-follow-ups).

## Dbrepl latest-row selection (X16)

See the [branch record](upstream/4.1-dbrepl-latest-row/status.md#dbrepl-latest-row-selection-x16).

## Dbaccessor pool cleanup (U14)

See the [branch record](upstream/4.1-dbaccessor-pool-cleanup/status.md#dbaccessor-pool-cleanup-u14).

## Agent-binary and lease-pin publication evidence

See the [branch record](upstream/4.1-agentbinary-conflict/status.md#agent-binary-and-lease-pin-publication-evidence).

## Nullable primary-key review split

See the [branch record](upstream/4.1-nullable-primary-keys/status.md#nullable-primary-key-review-split).

## Secret-query decisions

See the [branch record](upstream/4.1-crossmodel-secret-revisions/status.md#secret-query-decisions).

## Lookup-key NOT NULL decisions

See the [branch record](upstream/4.1-lookup-key-not-null/status.md#lookup-key-not-null-decisions).

## Objectstore review follow-up

See the [branch record](upstream/4.1-objectstore-conflicts/status.md#objectstore-review-follow-up).
