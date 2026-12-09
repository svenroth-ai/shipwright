# Architecture Brief: conversion-generator-retire-and-learnings

## The problem
A generated plugin conversion reproduces everything 1:1, so a dead rule is first turned into code, traced, promise-tested and locked, and only then removed. The generator needs a way to strike what protects no promise before the conversion converts it, and nine concrete gaps seen in the dfp-grade conversion need closing.

## What would newly, permanently exist
- A finding severity `retire` read by the existing findings reader, an `Rt-F-nn` unit kind placed before Ts/T1, stop-function leniency for that unit kind, a gate-1 block and a `retire` key in the decisions file.
- A closing-checklist section in the final report, a `host`/`before` field in savings, a pin-search root `shared/tests`, a `worktree add` retry helper, one shared text block of runner rules in every unit.

## Options
1. Extend the existing machinery as above (retire as a finding severity, its own unit kind before Ts/T1).
2. A separate retire phase or panel with its own answer file and checker.
3. Do nothing in the generator: retire by hand in the operator's own iterate before the campaign starts.
