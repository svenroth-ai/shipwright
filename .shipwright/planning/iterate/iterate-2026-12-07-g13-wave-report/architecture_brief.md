# Architecture Brief: removing a test the panel proposed

## The problem

A plugin conversion campaign now records, for tests tied to no promise, a proposal by three reviewers to remove some of them. Nothing yet acts on that proposal, and between the proposal and any action the code base keeps changing: a test that was removable may no longer be.

## What already exists here

- A sealed per-campaign record of the proposals, and a code check that says whether a test may be removed.
- Campaign units with a fix wave after the final conversion check, a checker for those units, and a final report.
- A frozen-file authority check and a bloat baseline.

## What would newly, permanently exist

One campaign unit type that removes one test, a checker for it that runs on the merge tree, one shared module for unit id shapes, and a section of the final report about tests.

## Options on the table

- **A:** One removal unit per proposed test, each with its own pull request and a check re-run at merge time.
- **B:** One removal unit for all proposed tests together.
- **C:** No removal unit: the final report lists the proposals and a person deletes by hand.
- **D:** Remove at the time of the proposal, before the conversion starts.

## Constraints that are not negotiable

A removal never rests on model opinion alone: the code check must agree on the tree the removal lands on. A removal unit never changes a locked promise. Reverting one removal must be possible. Campaigns created before the change read unchanged. Files are capped at 300 lines.
