# Architecture brief: which recorded decisions are still in force

## Problem
A project keeps every architecture decision in one append-only markdown log. Coding agents load a generated index of
that log before they work. The index lists every decision ever taken (about 140 KB, more than one read returns), and
there is no usable way to say that a decision was replaced by a later one.

## Proposed change
- A writer option "this decision replaces decision N": the new entry names N, and N is marked as superseded and names
  its successor (the log is no longer strictly append-only: two field lines of an old entry are rewritten).
- The same option on the per-run draft that parallel work uses; applied when drafts are numbered at release.
- The index lists only decisions in force, one line each without links; superseded and retired ones move to a second
  generated file.
- A check fails when a successor reference points to no decision.

## Constraints
- Ships to installed customer projects with old logs that have no status or successor fields.
- Other tools parse the log by heading and field lines.
- No database; markdown files in git, merged by git.

## Out of scope
Cleaning up one particular repository's old entries; deleting or shortening entry bodies.
