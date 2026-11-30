# Architecture Brief: f0-diff-selection

## The problem
F0 (the local pre-commit test gate of an iterate) runs all 18 test roots for every change: 25-30 minutes on a loaded
host, longer when several worktrees run at once. CI already runs every test on every PR. The target is code-done to
merged in about 30 minutes. Separately, a resumed F0 reused a green result a late fix had broken (PR #1143), heavy
local test runs outside F0 ignore F0's host slots, and a degraded host (process start 0.7 s instead of 0.02 s) made F0
time out with no hint why.

## What would newly, permanently exist
- A rule set in `shipwright_test_config.json` (`suite.selection`) plus two modules that decide, per change, which test
  roots run locally; the rest is recorded as skipped (never passed). CI is unchanged.
- A small host-health probe printed at F0 start.
- A shared "heavy test slot" helper that three heavy local runners enter.

## Options
- A. Unit-level selection: own tree, fixed fan-outs (shared -> shared roots, plugin -> integration-tests), plus every
  unit whose files name or import the changed file, followed transitively through shared code; anything unknown runs all.
- B. Per-test coverage-based impact analysis (map each test to the lines it executes, run tests whose lines changed).
- C. A static directory map only (plugin -> its unit; anything under shared/ or elsewhere -> all units).
- D. Keep F0 running everything; only make it faster (more parallelism, fewer slow tests).
