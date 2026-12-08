# Tz: conversion check of shipwright-grade (dfp-grade)

Run-ID: iterate-2026-12-08-tz-grade-conversion-check. Complexity: medium. Intent: change.

## Premise

The conversion is 1:1: no grading behaviour changes. This unit only proves it and records it.

## Work

1. Register `shipwright-grade` in `shared/config/plugin_conversion.json` (the registry of the
   existing `check_plugin_conversion.py`): items that must be gone from the prose, items that
   must exist in code, the promise list, the freeze test as sentinel, the seeded regressions.
2. Teach the checker's bundle step two things the grade plugin needs: a command below
   `scripts/tools/`, and a `${CLAUDE_PLUGIN_ROOT}` citation in the skill. The changelog entry
   keeps passing.
3. Add four seeded regressions (read-only, cap for a missing control, double consent, intent
   line) in the plugin's own test root, outside the golden folder: a generated launcher patches
   one shipped function and the unchanged scenario oracle must fail at the expected check.
4. Write the records beside the T0 outputs: the post-conversion inventory (new file, the T0
   inventory stays as it was), the trace export of the promise list, the Tz saving measurement
   and the orphan list. Nothing is removed.

## Not done here

- No change to golden traces, promise tests, locks, the golden harness or the conversion
  definition. The trace lock of the golden folder is written by the orchestrator at campaign
  end, so the freeze sentinel passes on an unfrozen tree today.
- Findings of the campaign are reported, not fixed.
- The checker stays an operator tool, not a CI step.

## Alternative rejected

A grade-only check script: the repository already has one conversion checker with a registry;
a second script would be a second definition of "converted".

## Test plan

Checker tests for the grade entry (real tree, real bundle, each forbidden item returning,
missing nested command), the seeded regressions, the plugin test root, `verify_local.py`.
