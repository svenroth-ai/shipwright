# Architecture Brief: stale status snapshots on the main branch

## The problem

Three generated status files are committed to a project's main branch but refreshed by nobody: an activity
dashboard, a session handover note and a readable view of the backlog. Readers see months-old state. The
operator has decided (binding): the dashboard stays on the main branch and is current at each release; the
handover note and the backlog view are no longer committed.

## What already exists here

- A release step that rebuilds and commits the compliance evidence before the release commit.
- A canonical ignore-rules block that is merged into customer projects and healed when a new work branch is set up.
- A finishing check that refuses a work branch that commits any of these generated files.
- Branch-update tooling that resets or carries these files around a merge.
- Local producers that rewrite all three during work.

## What would newly, permanently exist

A small step, run when an iterate's work branch is set up in any project, that stages the removal of the two
files from version control when the ignore rules already cover them, keeps the files on disk, puts a spare copy
into an ignored folder and tells the operator. It commits nothing. The framework maintainers keep it correct.
The release gains one more document it writes before its commit.

## Options on the table

- **A:** the staging step above, run automatically at work-branch setup.
- **B:** a command the operator runs by hand, announced by a warning.
- **C:** change only the ignore rules and documentation; do nothing about already-tracked files.

## Constraints that are not negotiable

- Never delete the content of the user's files.
- A commit in a customer repository needs the operator; nothing commits silently.
- The WebUI keeps reading the dashboard from the main branch.
