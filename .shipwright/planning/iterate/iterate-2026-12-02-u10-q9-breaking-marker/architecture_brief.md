# Architecture Brief: a pending changelog note can be marked breaking

## The problem
A release raises the major version only when a commit message says it is breaking (a `!` or a `BREAKING CHANGE:` footer). A pending changelog note that says "BREAKING" in its text does nothing: a fix commit with such a note gets a patch bump and the note sits under its normal category. An operator wants to mark one note breaking on purpose, without the tool guessing from the words.

## What already exists here
- Pending notes are small files, one bullet per file, named `<run_id>_NNN.md` under `CHANGELOG-unreleased.d/<category>/`, written by one tool (used by iterate F4 and the finalize bundle) and read at release by an aggregator that renders the section.
- The version suggestion is computed from commit messages only, in the changelog plugin.
- Old notes in the field have no extra data of any kind.

## What would newly, permanently exist
One agreed way for a note to say "breaking" that the writer, the aggregator and the version suggestion all read, plus a flag on the writing tool and a heading in the rendered section.

## Options on the table
- **A:** Put the marker in the file name (`<run_id>_NNN.breaking.md`).
- **B:** Put a marker line inside the note's text (a first line or a front-matter block).
- **C:** A side file next to the notes listing which notes are breaking.
- **D:** Do nothing; the operator types the major version by hand at release and edits the section.

## Constraints that are not negotiable
Notes written before this change must read exactly as they did; nothing may be guessed from a note's wording; a consumer who updates only part of the plugins must not break.
