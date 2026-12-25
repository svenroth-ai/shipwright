# Architecture Brief: operating a halted campaign

## The problem
A campaign unit halts as large because of a word in its description, or an operator merges a unit by hand. Getting the campaign going again needs manual edits and several commands, and nothing records that a review never ran.

## What already exists here
- An audited operator override for a unit's status.
- A declared-size header in unit specs, which can only raise the size.
- A tool that records and clears hard blockers.
- A terminal-only confirmation used to discard an unusable reviewer reply.

## What would newly, permanently exist
Two commands a person runs: one records a confirmed unit size in the unit spec, which the size classification then honours; one records a hand merge. Maintained with the campaign tooling.

## Options on the table
- A: the two commands.
- B: document the manual steps only.
- C: let a declared size always win.
- D: do nothing.

## Constraints that are not negotiable
An agent must not lower a unit's size or clear a blocker by accident or through the provided commands.
