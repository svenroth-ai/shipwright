# Iterate: shell tests count for requirements (issue #1342)

Type: feature

## Problem
Only Python and TS/JS tests can name a requirement. A project tested with Bash scripts shows
every requirement as untested, although the scripts run and report JUnit results.

## Acceptance Criteria
- A project switches shell tests on with `traceability.shell_tests: true`. A `# @covers FR-XX.YY`
  (or `/ACnn`) comment directly above a `check 'label'` line then links that check, identified as
  `<file>::<label>`, to the requirement, with its JUnit result.
- A tag above a line without a literal label is reported as an invalid tag, never counted.
- Without the switch, shell scripts are not read.

## Not included
The `@FR` title suffix, `# @covers-none` classes, `(T)` pointer lines in specs, and a list of
untagged shell checks (a script has no reliable way to tell a check from any other command).

## Known limitations
- A label ending in `[...]` does not match its result (the report reader strips that suffix):
  the link shows as not run.
- Two checks with one label in one file share one result.

## Gates (added after review)
- Removing a requirement fails while a shell check that lost its tag still runs.
- A change that switches `shell_tests` off cannot hide the links the base had.
- A relabelled or moved check counts as a move; the requirement split tool reads and rewrites shell tags.

Not detected: removing a requirement while its check is renamed and loses its tag in the
same change reads as a deletion (ordinary commands cannot be told apart from checks).

Heredoc bodies are not read. A quoted string spanning several lines is not recognised: a
tag inside it is read as real.
The requirement split tool also rewrites a moved tag that sits inside a heredoc body.
