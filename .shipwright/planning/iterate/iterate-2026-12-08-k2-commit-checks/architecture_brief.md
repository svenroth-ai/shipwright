# Architecture Brief: commit checks for the Shipwright repository

## The problem

Three shared rules exist only as prose: commit messages follow Conventional Commits, environment files are
never committed, and every database migration ships with a rollback file. Nothing stops a commit or a merge
that breaks one. A wrong line on the main branch and a committed secret cannot be taken back cheaply.

## What already exists here

- A git pre-commit hook for this repository only, installed per clone by a script, with two checks.
- A required CI job that already runs several repository scripts as merge gates, and a local wrapper that
  runs the same gates before a push.
- Stack profiles that name a project's migrations folder.
- Squash-only merging: one line per pull request reaches the main branch (the title, or the subject of a
  single commit).

## What would newly, permanently exist

One repository script holding the rules, one new commit-msg hook, a third pre-commit step, and one
pull-request-only CI step mirrored in the local wrapper. It writes no files. Consumer projects get nothing.
The Shipwright maintainers keep the rules and exemptions current.

## Options on the table

- **A:** A repository script with the rules, called by the git hooks and by one CI step that judges only the
  line that will land on the main branch.
- **B:** As A, but the CI step judges every commit of the pull request.
- **C:** A third-party commit linter and secret-file action, configured instead of own code.
- **D:** Add no new mechanism; keep the prose rules and rely on code review.

## Constraints that are not negotiable

The operator has decided: this repository only, no customer install path; the CI step judges the landed line;
no new CI trigger, permission, token, secret or third-party action.
