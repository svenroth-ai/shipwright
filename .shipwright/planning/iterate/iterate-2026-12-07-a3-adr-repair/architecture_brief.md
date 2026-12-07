# Architecture brief: repairing a project's decision log

## Problem
A repository keeps one append-only decision log (about 800 entries). Agents read a generated index of the decisions in
force before they work. Today the index is wrong: eight decisions are hidden because an import left a code block open,
their copies are listed in their place, two more entries are recorded twice, and several replaced decisions are still
listed as in force.

## Proposed change
A small script for this repository only (not part of the shipped product) applies a reviewed JSON plan to the log:
close the open code blocks, cut each duplicate to a stub that names the original and keeps its number, and mark pairs
of old and new decisions on both sides with the same two fields the product's writer already uses. Dry run by default;
a second run changes nothing. The plan file records the evidence for every pair.

## Constraints
- Entry numbers stay: commit messages and many files cite them.
- The log keeps its line endings.
- The copies with the older numbers survive.
- No shipped behaviour changes.

## Question
Should this be built this way?
