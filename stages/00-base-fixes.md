# Stage 00: base fixes

On 4.2: `pg-poc-4.2/00-base-fixes` at `812fd31271`, on `main` at
`a6056f4a692f`. It has one commit, which makes the trigger generator write
`gofmt`-clean code. The provisioner fix below is in `main` now. The rest of
this record describes the 4.1 stack.

Branch `pg-poc/00-base-fixes`, the bottom of the stack, on upstream `4.1`
at `fe1be69516`. It fixes pre-existing problems unrelated to the PoC.
Never commit stage work to it.

- Status: done, in review.

## Provisioner race fix and local restack (2026-12-08)

Cherry-picked the approved 4.0 provisioner fix `ebd7369a1a` as
`e036717ca3` on stage 00. This shared fix belongs below PostgreSQL-specific
work and is expected to arrive through a future 4.1 update. The upstream
fix and remaining live functional QA are tracked in the
[provisioner record](../upstream/4.0-machine-provisioner-retry/status.md).

Rebased the remaining layers locally, without pushing:

| Layer | New tip |
|---|---|
| 00 | `e036717ca3` |
| 01 | `77d5670acc` |
| 02 | `61392743ee` |
| 03 | `628736da72` |
| 04 | `79dc13d177` |
| 05 | `d3fc8b6d1a` |
| 06 | `351d77ee20` |
| 07 | `e9edbd9767` |
| 08 | `25819a65ce` |
| 09 | `25819a65ce` |

On 2026-12-08, atomically pushed these ten tips to `jameinel/juju` with
explicit per-branch leases and verified the published refs.

The old 08 and 09 tips were both `c8dd46a41f`; their new tips remain
identical. The top's tree delta from `c8dd46a41f` has the same stable
patch ID as the upstream fix. Range-diff shows all 174 later commits
unchanged. The separate `pg-poc/experiment-db-pool` branch was not rebased.

At `09=25819a65ce`, the provisioner-task, compute-provisioner and
container-provisioner package suites passed with `-race`; the new
regression passed 30 bounded race-enabled stress runs. `gci` left the
carried files unchanged. `STATIC_ANALYSIS=1 make pre-check` passed with
`govulncheck` unavailable and therefore skipped. Client and dqlite-enabled
agent binaries were built together in
`~/.copilot/session-state/02df604a-b5fc-4633-80bc-bb8eb5b758a5/files/pg-poc-25819a65/`;
the client reports commit `25819a65ce` and a clean tree. These binaries
have not been deployed or used for another scale run. Existing
controllers still run their previously deployed agents.

- `go.mod` pins `go 1.27.2`, and `domain/removal/service` uses generic
  methods, which need Go 1.27. `go build ./...` passes. The "method must
  have no type parameters" errors (seen in several stage sessions) came
  from an older `gofmt` on `PATH` (snap Go 1.24), not from the build. Use
  the Go 1.27 `gofmt`.
- With Go 1.27, `gofmt -l` listed only the generated trigger files; the
  other files were Go 1.24 `gofmt` artefacts. Fixed: `generate/triggergen`
  formats its output with `go/format`, and the trigger files are
  regenerated. `go generate ./domain/schema/...` must leave no diff.
- `go vet ./generate/...` flags a json tag on an unexported field in
  `generate/schemagen/jsonschema-gen/reflect_test.go`. It is intentional
  (the test checks such fields are ignored) and suppressed for
  golangci-lint with `//nolint:govet`, so it is left as is. Plain
  `go vet ./...` is not a gate in this repository.
- `make pre-check` runs static analysis only with `STATIC_ANALYSIS=1`. It
  needs golangci-lint 2.14 exactly, and `shellcheck` on `PATH`.
