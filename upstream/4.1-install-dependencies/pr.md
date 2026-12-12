`make install-dependencies` omits development tools used by the build and
static analysis. Require Go before invoking Make, install the missing system
packages and declare the Go tools in `go.mod`.

`make install-dependencies` installs the declared Go tools using
`go install tool`. This uses the module's selected versions and can replace
same-named binaries in GOBIN; Go refuses to overwrite non-object files.
Repository checks use `go tool`, so they do not depend on PATH-selected tool
versions. Keep the yq capability check and report installation failures
explicitly.

The tools share the application's module graph. golangci-lint's dependencies
raise some existing Go module versions; go-licenses v2 is needed to compile
against the selected shared dependencies. Allow BSD-0-Clause and UPL-1.0 in
the license check. The existing Oracle SDK offers Apache-2.0 or UPL-1.0.

## Checklist

- [x] Code style: imports ordered, good names, simple structure, etc
- [ ] ~Comments saying why design decisions were made~
- [ ] ~Go unit tests, with comments saying what you're testing~
- [x] Integration tests, with comments saying what you're testing
- [ ] ~doc.go added or updated in changed packages~

## QA steps

On a host with LXD configured and network access, create a fresh Ubuntu
container and mount a checkout of this branch read-only:

```sh
git clone --branch 4.1-install-dependencies \
  https://github.com/jameinel/juju.git juju-deps-qa
cd juju-deps-qa
lxc launch ubuntu:24.04 juju-deps-qa
lxc exec juju-deps-qa -- cloud-init status --wait
lxc config device add juju-deps-qa checkout disk \
  source="$PWD" path=/home/ubuntu/juju readonly=true
lxc exec juju-deps-qa -- apt-get update
lxc exec juju-deps-qa -- apt-get install -y make
lxc exec juju-deps-qa -- snap refresh
lxc exec juju-deps-qa -- snap install go --classic
```

Go and Make are prerequisites. Install the dependencies as the container's
Ubuntu user:

```sh
lxc exec juju-deps-qa --user 1000 --group 1000 \
  --env HOME=/home/ubuntu --cwd /home/ubuntu/juju -- \
  make install-dependencies
```

The target should complete, installing system packages and all six Go tools.
Check the installed tools and the versions selected by the module:

```sh
lxc exec juju-deps-qa --user 1000 --group 1000 \
  --env HOME=/home/ubuntu --cwd /home/ubuntu/juju -- bash -c '
    set -e
    gobin="$(go env GOBIN)"
    if [ -z "$gobin" ]; then gobin="$(go env GOPATH)/bin"; fi
    for tool in gcc jq shellcheck yq; do
      command -v "$tool"
    done
    for tool in golangci-lint gci stress shfmt go-licenses govulncheck; do
      test -x "$gobin/$tool"
      go version -m "$gobin/$tool"
    done
    go tool golangci-lint --version
    go tool go-licenses check --help
  '
```

All six binaries should exist, their module versions should match `go.mod`,
and golangci-lint should report 2.14.x. `go tool` should work without GOBIN
on PATH. In this disposable container, verify that rerunning just the Go-tool
installation target replaces an existing same-named executable:

```sh
lxc exec juju-deps-qa --user 1000 --group 1000 \
  --env HOME=/home/ubuntu --cwd /home/ubuntu/juju -- bash -c '
    set -e
    gobin="$(go env GOBIN)"
    if [ -z "$gobin" ]; then gobin="$(go env GOPATH)/bin"; fi
    cp /usr/bin/false "$gobin/gci"
    make install-development-go-tools
    "$gobin/gci" --version
  '
```

The repeated install should succeed and `gci --version` should work. Go
refuses to overwrite a non-object file, such as a shell script, at the same
path. Check that an incompatible yq is rejected:

```sh
lxc exec juju-deps-qa --user 1000 --group 1000 \
  --env HOME=/home/ubuntu --cwd /home/ubuntu/juju -- bash -c '
    set -e
    tmp="$(mktemp -d)"
    ln -s /usr/bin/true "$tmp/yq"
    if PATH="$tmp:$PATH" make install-snap-dependencies; then exit 1; fi
    rm "$tmp/yq"
    rmdir "$tmp"
  '
```

The target should report an incompatible yq without replacing the executable.
Remove the disposable container after QA:

```sh
lxc config device remove juju-deps-qa checkout
lxc delete --force juju-deps-qa
```

## Documentation changes

None

## Links

None
