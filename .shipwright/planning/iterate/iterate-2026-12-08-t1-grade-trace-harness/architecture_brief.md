# Architecture Brief: golden traces of shipwright-grade

## The problem

A command-line grading tool is about to be restructured under the rule that its behaviour does not
change. Today nothing records its whole observable behaviour, so a change in a report, in an exit code
or in what is sent to GitHub could pass unnoticed.

## What already exists here

- Unit tests of the tool, asserting selected properties.
- A shared trace recorder and freeze mechanism, already used for one other plugin.
- Two injection points in the command (for the GitHub CLI and for the one network clone).

## What would newly, permanently exist

A test directory in the tool's test root: five scenarios, their committed recorded outputs, checks per
acceptance criterion and a check that every command and condition of the instructions is mapped. It
runs with the tool's tests. Whoever changes the tool's output or the shared grading rubric keeps the
recorded outputs correct; after the operator's approval they are frozen by hash.

## Options on the table

- **A:** Recorded full outputs per scenario, compared on every run.
- **B:** Only property checks per acceptance criterion, no recorded outputs.
- **C:** Do nothing and rely on the existing unit tests during the restructuring.

## Constraints that are not negotiable

No file the tool runs may change in this step. No scenario may reach the network. The shared recorder
is not modified.
