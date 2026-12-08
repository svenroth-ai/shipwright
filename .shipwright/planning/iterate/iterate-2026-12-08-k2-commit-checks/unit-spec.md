# Unit K2: monorepo commit checks (campaign agent-docs)

Complexity: medium

## Scope (from the campaign brief, unit K2)
Monorepo only: no consumer install path exists, and none is added. A commit-msg hook in `scripts/hooks/`
and a CI check for Conventional Commits; `.env` and `down.sql` (the stack profile's `migrations`) checks in
`scripts/hooks/pre-commit`.

## Operator change to the scope
The CI check judges the line the squash merge puts on main (the PR title when the PR has several commits,
else the single commit's subject), not every commit of the pull request. The repository merges by squash only,
with the host setting `COMMIT_OR_PR_TITLE`. Approved shape: one pull-request-only step; no new trigger,
permission, token, secret or third-party action.

## Done when
- Each check fails on its violation and passes legitimate cases.
- The installer installs the commit-msg hook without replacing a different `core.hooksPath`.
- The check never fails the repository's existing automated commits (triage sweeps, merges, release,
  dependency bot).

## Acceptance criteria
- FR-01.17 AC11: commit and landed-line Conventional Commit rule, with a refusal that says how to repair it.
- FR-01.17 AC12: no environment file; a new database migration brings its rollback file; no rollback file
  among the forward migrations; removals pass.
