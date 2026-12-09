# Architecture Brief: stop reading a short name/name as a GitHub name

## The problem
The grade command is run from the folder the session is in. An input shaped `name/name` that is no folder there (for example a mistyped relative path such as `work/myapp`) is today read as a GitHub address, cloned from github.com and graded with GitHub enrichment on and no flag, so a stranger's public project can be graded as the user's own.

## What would newly, permanently exist
Nothing. This removes behaviour from machinery that already exists: the target resolver and the clone address check, with the skill text, help and one criterion wording brought in line.

## Options on the table
- **A:** Stop the run with an error when a `name/name` input is no folder; fetch only addresses written in full (`https://`, `ssh://`, `git@host:`).
- **B:** Keep fetching `name/name` but only when a flag asks for it.
- **C:** Do nothing and keep the warning sentence in the skill text.

## Constraints that are not negotiable
The operator decided at gate 1 that the shorthand is dropped. A full web address keeps working exactly as today.
