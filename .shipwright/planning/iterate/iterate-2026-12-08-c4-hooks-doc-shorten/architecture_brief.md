# Architecture Brief: shorten the hooks and pipeline reference and cap its size

## The problem
The reference that says what fires when and who reads and writes what has doubled in 90 days (about 784,000 bytes), mostly history and reasons. Agents that look something up read far more than what is in force.

## What already exists here
- Decision records and git hold history and reasons.
- Tests pin single phrases of the document; a root rule says to search it, not read it whole.

## What would newly, permanently exist
One test that fails when the document grows past a byte ceiling. Whoever adds text keeps under it or raises it in a visible diff.

## Options on the table
- **A:** cut the text and add a size ceiling test.
- **B:** cut the text, no new test.
- **C:** do nothing.

## Constraints that are not negotiable
Headings and phrases that other files or tests depend on stay.
