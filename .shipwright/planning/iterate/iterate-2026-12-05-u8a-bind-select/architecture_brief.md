# Architecture Brief: u8a-bind-select

## The problem
The product's key scenarios (a release, an adoption, a profile choice, a finding that lands in the inbox, parallel changes, a grade, an audit) each have deterministic tests today, but nothing says which test proves which scenario, and nothing says which scenarios a given change can break. Running all of them per change is too slow; the operator asked for at most 2 scenarios and 5 minutes of test time per change, to be measured on real recent changes before it is committed to.

## What already exists here
- The local test gate selects whole test roots (hundreds of tests each) from the change's files, by following the file names that test files mention; CI runs everything.
- Requirement tags (`covers`) bind a test to a requirement and are read by the F11 test-tag gate; a `scenario` classification does not exist.
- Diff-gated markers (`slow_git`) deselect one named group of tests unless the diff touches its listed trigger paths.
- The intent file lists the scenarios; a parser reads it.

## What would newly, permanently exist
A pytest mark that binds a test file to one scenario, a config file with limits, measured minutes and the reasons for unbound scenarios, and a small tool that reads marks plus a change's files and prints the scenarios the change can reach, at most 2 within 5 minutes, with a check mode that fails when marks, intent and config disagree. The check keeps the bindings correct from now on (it runs in the test suite).

## Options on the table
- **A:** A mark on the test files, read from source; a tool that follows the names in a change's files to the marked tests and ranks the reached scenarios.
- **B:** A list in the config naming, per scenario, the test files and the source paths that trigger it, maintained by hand.
- **C:** Extend the existing root-level test selection with a per-scenario level.
- **D:** Do nothing: run every scenario test in the release suite only.

## Constraints that are not negotiable
Per change at most 2 scenarios and 5 minutes (operator, 2026-11-28); one pytest root per process; a confirmed element of the intent file is never changed.
