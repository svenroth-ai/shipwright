# Architecture brief: models decide waiting documentation notes at release

## Problem
Projects collect one short note per change (a lesson, a convention, a structure change). A release no longer copies
them into the documents agents read; a person must answer each one. At about a hundred notes a month that does not
happen, so the notes only pile up.

## Proposed change
At release, independent models judge each waiting note: keep or delete, with a flag for "this changes the project's
constitution". Only unanimous answers act (keep writes the note's own words as a rule, delete removes it). A split or
a flag leaves the note for the operator; a missing answer leaves it for the next release. A script builds the request,
checks the answer shape and decides. Outside models see note texts and the target document's rules only, screened for
secrets, over the already configured review routes. Releases without a person never block.

## Options
1. Do nothing: a person answers every note.
2. One model decides alone.
3. Unanimity of independent models, disagreements to the person (proposed).
4. Delete notes older than a set age without any judgement.

## Constraints
- Ships to customer projects; they may have no outside model.
- Nothing is deleted without unanimous answers; deletions stay recoverable from version control.
- Note text is untrusted input; the judging models must have no tools.
- The owner of the product requires this behaviour: internal and external review decide, only disagreement reaches them.

## Question
Should this be built this way, and is there a smaller thing that would do?
