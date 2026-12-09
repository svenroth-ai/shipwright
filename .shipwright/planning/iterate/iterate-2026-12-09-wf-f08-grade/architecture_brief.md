# Architecture Brief: which event log counts when two are present

## The problem

A repository grader reads a project's own records when they exist. A project can hold an old single log
and newer small per-run files at once. Which one is read today depends on file modification dates, which
a fresh copy of the same commit sets anew, so one commit can be graded from records or by estimate.

## What already exists here

- A routing step that classifies the records as valid, stale, partial or absent.
- Events that carry a timestamp inside them.

## What would newly, permanently exist

One small module that reads the timestamps inside the candidate files and picks the one with the newest
event. Nothing is written anywhere.

## Options on the table

- **A:** pick by the newest timestamp found inside the files.
- **B:** always read the per-run files when any exist.
- **C:** do nothing and say in the report that the choice depends on file dates.

## Constraints that are not negotiable

The graded repository is only read. The report's field structure is a versioned contract.
