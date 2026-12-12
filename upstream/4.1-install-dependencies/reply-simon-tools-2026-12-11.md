Moved the development tools into the root `go.mod` tool stanza. The
installer uses `go install tool`, and the repository's static-analysis
checks use `go tool` so they select the module's versions.

The shared graph upgrades some existing dependencies. go-licenses v1
does not build against the copy library selected by golangci-lint, so
the tool stanza uses v2. The license allowlist includes BSD-0-Clause and
UPL-1.0; the existing Oracle SDK is also available under Apache-2.0.

The clean Ubuntu installation and repeated Go-tool installation passed.
Go replaces an existing binary, but refuses to overwrite a shell script at
the same path. Before merging the latest 4.1, govulncheck reported eight
advisories with Go 1.27.4. The merged base requires Go 1.27.5 and includes
security dependency updates; the post-merge vulnerability result is not yet
known.

Would you prefer using the developer's PATH-selected gci rather than
`go tool gci`? The latter selects the version declared by the module.
