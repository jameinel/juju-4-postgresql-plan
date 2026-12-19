Added focused tests for two failure paths: a failed URI-alias allocation,
including retry and reuse, and a failed checkpoint connection open, including
readability of the applied transaction and a successful later checkpoint.

The two tests pass, as do all 57 VFS-extra tests in an AddressSanitizer
build. Local GCC coverage confirms the previously unexecuted alias-reuse and
checkpoint-open failure paths now run. Codecov will recalculate patch
coverage after the commit is pushed; its base report is currently missing.

A separate Juju single-voter workload exited with SIGSEGV. Its cause is still
unknown, and these tests do not reproduce or fix that crash.
