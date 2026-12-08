# Architecture Brief: promise tests of shipwright-grade

## The problem

A command-line grading tool is about to be restructured under the rule that its behaviour does not
change. Its nine acceptance criteria are named by unit tests that call internal functions; several of
those pass although the criterion is not kept, and they would be rewritten together with the code.

## What already exists here

- Unit tests of the tool, calling its modules directly.
- Recorded full outputs of five scenarios through a replay driver.
- A shared lock that stores a hash per test and is already used for one other plugin.

## What would newly, permanently exist

Tests per criterion that only run the command and read what it printed, left on disk and tried to send,
a list of the promises, and a hash lock over those tests. Whoever changes what a criterion promises
changes the test and needs a recorded approval for the lock.

## Options on the table

- **A:** New black-box tests per criterion with their own list and lock.
- **B:** Lock the existing unit tests that already name a criterion.
- **C:** Do nothing beyond the recorded outputs.

## Constraints that are not negotiable

No file the tool runs may change in this step. No test may reach the network. The shared recorder and
lock writer are not modified.
