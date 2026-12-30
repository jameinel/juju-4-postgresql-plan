---
name: upstream-breakout
description: Select the next prioritized upstream breakout or a named task, discuss any open scope, then claim agreed work and prepare the implementation and PR for human review.
---

# Upstream breakout

The planning repository is three directories above this skill's directory.
Resolve its documents there even when the session runs from the parent
directory containing the Juju worktrees. Read the planning `AGENTS.md`,
`UPSTREAM-PLAN.md` (especially **Breakout queue** and **Breakout claims**),
`UPSTREAM-CANDIDATES.md` for scope, and the selected `upstream/<branch>/status.md`
if one exists. Read the full acceptance criteria and target repository's
instructions before implementation.
Use [references/validation.md](references/validation.md) for validation
and dispatch details. Consult `UPSTREAM-FIXES.md`, `UPSTREAM-DONE.md`, and PoC
code only when needed for the assigned task.

The plan's **Purpose and SQL/schema acceptance** section governs the approach:
fix upstream SQL/schema root causes rather than merely accommodating them at
Go conversion boundaries. The final implementation remains SQLite/dqlite-only;
the PostgreSQL PoC is evidence, not a required design or runtime dependency.

## Select and reserve work

1. Honor a named task; if unavailable, explain why rather than silently
   substituting another. Otherwise follow **Breakout queue** in rank order,
   not the order of PRs, branch records or candidates. Skip claimed, blocked,
   superseded or completed work. Check the specific objects and behavior
   against current code and PRs: a shared dialect ID does not mean the same
   fix. Use the queue's exact finding ID (where present) and title when
   describing the choice, and say why it comes next.

   - **Ready:** confirm the linked scope, prerequisites and regression cases.
   - **Needs decision:** take up the discussion now, not a lower-ranked
     implementation. Present the evidence, recommend a bounded scope and
     tests, and ask the user to settle the open question. Wait for agreement
     before claiming, creating a worktree or writing code.
   - If no ranked item is available, recommend the best remaining unclaimed
     work from the plan and candidates for scoping. Ask before proceeding.

   Stop and ask if the proposed approach would mask the root cause, leave a
   mismatched representation intact, or require a scope change.
2. Coordinate an exclusive reservation window with the coordinator. Re-read
   the queue, claims, linked scope and any task record; confirm the candidate
   has not been claimed, started or superseded. Record the task link and owner/session
   in the claim table before creating the worktree. Create its branch/task
   directory and `status.md` if needed; record scope, prerequisites, approved
   behavior and acceptance there. A candidate needing design agreement is
   not a dispatchable task. Do not assign new work without that agreement.
3. Choose the target branch by the plan's **Target branch** section: `main`
   for anything with a schema change, and 4.1 only with the user's agreement.
   Check that branch's current code, GitHub PRs, branch and worktree names, and
   the exact prerequisite state. Refresh and record the upstream base commit.
   If a conflict, duplicate, unavailable prerequisite, or unexpected
   dependency appears, mark the branch record blocked and ask the user; do not
   appropriate another owner's checkout.
4. Create the dedicated worktree and branch from the verified base, except
   for an explicitly documented stack. Set up dqlite as directed by the plan;
   it differs between `main` and 4.1. Record the actual base and worktree in `status.md`.
   A claimed task is not permission to reset, switch, rebase, or otherwise
   alter another worktree.

## Implement and prepare review

- Implement one review concern using the target branch's APIs and tests.
  Respect the task's paths, behavior contract, regression cases and the
  working agreement in the plan. Ask the user about substantive ambiguities;
  mark `status.md` blocked while waiting. Do not silently widen scope.
- For SQL/schema tasks, explain why the changed SQL and stored types address
  the identified issue. Go formatting/parsing or SQL casts alone are not a fix
  for an incorrectly typed schema. Keep genuine legacy/API conversions at
  their compatibility boundaries, and distinguish documented driver
  workarounds from schema corrections.
- Validate the actual change using the reference guide and the task's own
  requirements, including SQLite and real dqlite for SQL/schema changes.
  Passing tests on those backends does not establish portable SQL. PostgreSQL
  execution is optional for resolving ambiguity, not an upstream dependency;
  ask the user when needed and report it separately. Report failed, skipped,
  and unavailable checks honestly. Coordinate resource-intensive tests with
  the user when needed.
- Record progress, heads, dated evidence and next actions only in the branch
  record after worktree creation, a blocker, and completion. Do not update
  the shared plan, finding register or completed summary on every change.
  Notify the coordinator of new findings or cross-branch effects, retaining
  the supporting evidence in the branch record. Retain the claim while
  waiting for input; do not treat a paused session as abandoned. Only release
  or reassign a claim with the owner's or user's explicit authorization.
- When ready, create a conventional code commit on the upstream branch with
  the required co-author trailer. Present the exact branch, destination, and
  commit before pushing. A push is not PR publication and does not replace
  review of the PR text.
- Prepare the exact PR title, base, head, body, and create action locally.
  Save the description as `upstream/<branch>/pr.md`; keep any replies beside
  it as `reply-<topic>.md`. Do not put new review drafts in the repository root.
  Follow the target repository's PR guidance: write a prospective merge
  message with reproducible functional QA steps, not review history or a
  completed-test log. Show it to the user and obtain explicit approval of
  that content and action before creating the PR, including a draft PR.
  If the user requests changes, show the revised content for approval.
- Once published with approval, record the PR link, verified head and next
  actions in `status.md`. Hand source/merge revisions and PoC reconciliation
  obligations to the coordinator for the shared summaries; do not restack
  the PoC or maintain its stage progress as part of this stock-upstream task.
  Do not merge, modify published PR content, or resolve review threads
  without separate explicit approval.

## Finish the breakout

Record progress and drafts as you go without committing intermediate planning
changes. Once the breakout is finished, the upstream code is pushed, and the
approved PR is published and verified, make one local planning commit in the
shared planning checkout, separate from the upstream code commit. Include only
this task's planning changes, such as the reservation, branch record, and
review artifacts. If approval, push or publication is pending or blocked,
leave the planning changes uncommitted and report them at handoff; do not
publish without the required approval.

Follow `AGENTS.md`: commits containing only the breakout's owned directory
do not need the shared commit lock; commits containing shared files do.
Inspect the index before staging and use an explicit path-limited commit to
preserve other sessions' staged work. Use a conventional commit message and
the required co-author trailer. If the commit is blocked, report what is
still uncommitted. Do not push the planning commit without explicit approval
of the commit, destination, and action.

Report the worktree, upstream branch and code commit, planning commit,
validation, PR link if published, and remaining review/CI/QA actions.
