# Architecture Brief: compliance-release-hygiene

## The problem

A release can commit an evidence document that says "commit history unavailable". A requirement whose latest test run
recorded failures can still read as tested. A reader of the evidence cannot tell a run of every test from a run of only
the tests a change could reach. (Two further fixes, an ignore rule and a shorter skill description, add nothing.)

## What already exists here

- The release refresh already refuses a failed producer, a non-converging pass and a shrunken document.
- The local test runner already records, per run, which test groups it ran and which it skipped, in a local manifest.
- Completed changes are written to an append-only event log with a test count block; the reports guess a full run as
  "at least half of the largest run ever recorded".

## What would newly, permanently exist

One optional field in the event's test block (`scope`: full or diff), filled by code at finalization from the runner's
manifest and read by the compliance reports; and one more refusal in the release refresh.

## Options on the table

- **A:** write the field from the runner's manifest and let the reports treat a `diff` run as not a full suite.
- **B:** write the field into the results file at the finalization step by the agent, same readers.
- **C:** keep the size heuristic only; add no field.

## Constraints that are not negotiable

The event log is append-only and read by an external web UI, so the change must be additive; past events stay as they are.
