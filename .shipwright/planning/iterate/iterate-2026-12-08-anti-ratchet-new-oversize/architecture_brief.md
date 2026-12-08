# Architecture Brief: size limit for files a change makes too long

## The problem

The project limits file length (300 lines for source and tests, 400 for prompt files). Over-long files that were
accepted are listed in a baseline file. A file that becomes too long for the first time and is not listed is only
reported, so 13 such files reached the main branch and were found later by an audit.

## What already exists here

- A size checker with a baseline: run by the git pre-commit hook and by a required CI check; it refuses growth of
  a listed file.
- A session-end hook that nags about files an agent made too long.
- A periodic audit that reports unlisted over-long files.

## What would newly, permanently exist

One additional refusal rule inside the existing checker: a commit or pull request that makes a file too long for
the first time without listing it is refused. No new workflow, hook, credential or stored data. It is kept correct
by the checker's tests.

## Options on the table

- **A:** the existing checker judges only the files of the change, comparing before and after.
- **B:** the existing checker refuses every unlisted over-long file in the repository.
- **C:** the audit files a follow-up card per unlisted file; nothing is refused.
- **D:** do nothing.

## Constraints that are not negotiable

- A repository that already holds unlisted over-long files must not be blocked on its next unrelated change.
- No second checker beside the existing one.
