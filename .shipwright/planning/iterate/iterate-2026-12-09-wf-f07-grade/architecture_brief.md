# Architecture Brief: same grade for a folder and a fresh clone of one commit

## The problem

A repository grader promises the same grade for the same commit. Today a folder on a developer's
machine and a fresh copy of the same commit can be graded differently: the folder's unsaved work
counts, the two read different stretches of history, and licence data depends on what is installed.

## What already exists here

- A read-only grader that clones a web address into a temporary directory and removes it afterwards.
- One hardened runner for every git call; reused file scanners that walk a directory.
- A note in every report about the limits of the grade.

## What would newly, permanently exist

For a local folder, a temporary checkout of its current commit is made per run, graded and removed.
It writes nothing into the graded repository. The grader's maintainers keep it correct.

## Options on the table

- **A:** grade a temporary checkout of the commit; fetch remotes with all commits but only one commit's files.
- **B:** keep reading the folder, and filter its file list to what git tracks.
- **C:** do nothing to the reading; state in every report that a folder and a clone can differ.

## Constraints that are not negotiable

The graded repository must not change. No network access for a local folder. The report's field
structure is a versioned contract with an external consumer.
