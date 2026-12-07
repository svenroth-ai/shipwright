# Architecture brief: retention rule for a decision log

## Problem
A repository keeps one append-only decision log (about 800 entries, 1.3 MB). Many entries are records of finished work
(file splits, lowered size limits, campaign wrap-ups, wording and dependency fixes), not decisions. Agents read a
generated index of the decisions in force before they work, so these records cost reading time and hide real rules.

## Proposed change
Cut each such entry, and each entry already marked as replaced, to a short stub: heading, status, date, section, run
id and the link to a long-form record. The number and title stay. The removed text stays in version-control history.
A maintainer script applies a committed JSON list (entry, class, evidence). The tools that record a decision print one
paragraph saying what is not a decision; the instructions for the recording step say the same.

## Options
1. Do nothing: the index is under its size ceiling today.
2. Only mark such entries retired and keep the bodies.
3. Stubs as proposed, applied once, rule as text for new entries.
4. Stubs plus a mechanism that retires new records automatically at release.

## Constraints
- Entry numbers stay: commit messages and many files cite them.
- Other readers parse the run id, section, date, status and title of every entry.
- An operator has already decided that records of finished work and replaced decisions become one-line stubs.
- Every change run must still record an entry.

## Question
Should this be built this way?
