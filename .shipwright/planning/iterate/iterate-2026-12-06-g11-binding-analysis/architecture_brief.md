# Architecture Brief: classify a plugin's tests and check the chain from requirement to test

## The problem

A plugin conversion should leave behind a promise that holds from product intent to test, and a test set where every test has a reason to exist. Today nothing tells which tests protect a promise, which only exercise code a promise test also reaches, and which are placed by neither; and a requirement can lack a capability, or a criterion a test that runs, without any gate noticing.

## What already exists here

- A coverage tool that reports which criteria carry a `covers` marker (text match, no skip handling).
- A weight inventory listing gates and hooks with their anchors.
- An orphan list of tests whose module is gone, written by the operator-approved closing unit.
- A gate-1 document the operator reads and answers once, built from four outputs of the first unit.
- An audit that reads the capability column and the product intent (inside another plugin).

## What would newly, permanently exist

One new tool command and one new output file of the first unit (per-test classes plus the chain data), one new read-only section of the gate-1 document, a refusal of that document while the chain has a gap, and a stamp in new campaign directories that lets older campaigns keep working unchanged. The code that keeps it correct is its own test suite and a fixture of the grade plugin pinned at a commit.

## Options on the table

- **A:** A static analysis (AST, import resolution, no execution) in shared libraries, feeding the existing first-unit outputs and the gate-1 document.
- **B:** Ask the model to sort the tests and the chain, record its answers.
- **C:** Extend the existing coverage command with skip and class handling instead of a new command.
- **D:** Do nothing: keep reporting marker coverage only.

## Constraints that are not negotiable

Analysis must never execute repository code. Campaigns created before the change must still read and extend. Files are capped at 300 lines.
