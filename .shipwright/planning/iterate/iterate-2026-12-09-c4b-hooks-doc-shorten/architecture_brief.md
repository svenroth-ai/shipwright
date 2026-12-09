# Architecture Brief: shorten the second half of the hooks and pipeline reference

## The problem
The reference that says what fires when and who reads and writes what is mostly history and reasons in its second half. Agents that look something up read far more than what is in force.

## What already exists here
- Decision records and git hold history and reasons.
- Tests pin single phrases of the document; a root rule says to search it, not read it whole.
- A test already fails when the document grows past a byte ceiling; the first half is already shortened.

## What would newly, permanently exist
Nothing new. The existing byte ceiling is lowered.

## Options on the table
- **A:** cut the second half and lower the ceiling.
- **B:** cut it and leave the ceiling.
- **C:** do nothing.

## Constraints that are not negotiable
Headings and phrases that other files or tests depend on stay.
