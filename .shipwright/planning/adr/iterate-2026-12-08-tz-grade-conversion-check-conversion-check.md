# Conversion check of shipwright-grade (campaign dfp-grade, unit Tz)

Run-ID: iterate-2026-12-08-tz-grade-conversion-check

## What was built

`shipwright-grade` is registered with the existing conversion checker
(`check_plugin_conversion.py`, registry `shared/config/plugin_conversion.json`). The bundle
step follows a command below `scripts/tools/` and a `${CLAUDE_PLUGIN_ROOT}` citation. An optional
`required` list names the trace-comparison and coverage tests that must have run and passed.
Four seeded regressions (AC01, AC06, AC08, AC09) with an unseeded control live beside the
plugin's tests, outside the frozen golden folder.

## Result of the check

- Full checker run with JUnit report, bundle and `verify_local`: converted.
- Inventory of the live skill is consistent (`dfp-grade-t0/inventory_tz.json`). The T0
  inventory and the conversion definition stay as recorded and name the old single-file shape.
- Trace files are unchanged since they were recorded; there are no approved deltas.
- Coverage: all nine criteria. Binding: no orphan, so the orphan list is empty.
- Saving record (`tz`): 489 test cases, 277.1 s of JUnit time on the Windows host, 253 lines of
  skill prose (SKILL.md plus two references), 5 gates, no pin replaced, no orphan removed.
  Against T0 (407 cases, 30.0 s, 226 lines) every figure grew: the conversion adds golden,
  promise and seeded tests, and moved prose is still prose.

## Internal review

Architecture arm: approve. Plan arm: findings on the bundle path, the vacuous freeze sentinel,
named deciders and the final full run; each was checked or recorded. Spec and code reviewers
passed on the final code commit (one low, optional shape check not taken: a wrong shape still
fails the check). Doubt reviewer: four points, answered under Limits.

## External review

Plan: one approve, one revise (integrated: unseeded control, required trace tests, a same-named
command at another path). Architecture: both approve. Code: one approve, one revise. The passing
control for the required-test check was added. The request to stop on the bundle command line
was declined: the paths predate the conversion (change #1254), so it is recorded as finding F-18.

## Limits (accepted, not fixed)

- The bundle check starts the command with `--help` in the checker's environment. It does not
  load the scoring engine and does not run the skill's literal line (F-18). One real grade from
  the built bundle, by its bundle path with its packages supplied, exited 0 in this unit.
- A JUnit report from a filtered run would satisfy a parametrized test with one case. The
  documented command runs the whole root; this unit's report held every scenario case.
- Without `golden.lock.json` the freeze sentinel passes on an unfrozen tree. The orchestrator
  writes the lock at campaign end.
- The grade cases of the checker tests live in a shared root that local diff selection does not
  run for a grade-only change; CI does.
- Real-model runs are the operator's, not part of this unit.

## Confidence calibration

Probes: unseeded run through the seeding launcher (S1, S5); a seed with a missing target (not
counted as caught); a real grade from the built bundle; bundle drift verification; the saving
record against its final-report reader (only `after_wave` missing, as expected); the orphan
file read by the binding analysis. No probe found a defect.
