Regarding [Van Cleef's review](https://github.com/juju/juju/pull/23764#pullrequestreview-6118409647):

The follow-up logs each failed attempt before checking the retry limit,
so the final failure is numbered too. It also quotes the channel argument;
the current matrix is static, so this is argument handling rather than a fix
for an existing injection risk.

I exercised the workflow's loop with mocked installs succeeding on attempts
1, 2 and 3 and with all attempts failing, and checked the extracted step with
ShellCheck. The migration job itself was not run locally.
