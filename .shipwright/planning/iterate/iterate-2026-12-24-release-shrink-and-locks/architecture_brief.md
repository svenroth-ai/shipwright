# Architecture Brief: release-shrink-and-locks

## The problem
Releasing a project can stop twice with no way forward through the release tool: an evidence document that is
legitimately much shorter than before is refused, and empty lock files the release itself left behind count as
a person's unrelated work.

## What would newly, permanently exist
A switch on the release command that forwards an existing override, and a small shared rule saying which two
lock files are the release's own, used by four tree checks.

## Options
A. Forward the override as a command switch, asked of the operator; filter the two lock files at each tree check.
B. Forward the override automatically when only the evidence format changed.
C. Ignore the lock files through the project's gitignore template or the local git exclude file.
D. Have the release delete its lock files before each check.
