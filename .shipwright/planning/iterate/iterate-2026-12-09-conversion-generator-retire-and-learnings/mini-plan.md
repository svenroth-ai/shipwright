# Mini-plan: conversion generator retire step and dfp-grade learnings

Run ID: iterate-2026-12-09-conversion-generator-retire-and-learnings. Spec: `.shipwright/planning/iterate/2026-12-09-conversion-generator-retire-and-learnings.md`.

## Approach (chosen)
Extend, do not duplicate. A retire proposal is an ordinary `F-nn` finding with one extra severity word, so it flows through the existing findings reader, decisions file, gate-1 document, `extend`, stop function and final report.

1. `findings_disposition.retire_findings`: reads `Severity: retire (a-d)` plus `Evidence:`; returns the valid ones and a list of problems (code decides, no AI).
2. `conversion_report` refuses a findings file with a half-written retire finding; template lists `retire` ids (key only present when there are some); `validate` pins the list; `resolve` maps `take along` to `retire`.
3. Gate-1 section 6a shows them apart with the four reasons and the never-list.
4. `extend` builds `Rt-F-nn` units chained after T0, T1/Ts depend on the last; text in `conversion_extend_retire.py`.
5. Stop function: `Rt` units may record `change`/`remove`; no lock exemption; not a wave unit (wave checker untouched).
6. Final report: label, refuses a retire answer with no unit; `_lost` explains tests removed in a merged `Rt` unit.
7. Learnings: pin roots include `shared/tests`; savings `before`/`host`, growth wording, `conversion_wave.py host`; closing checklist section; `;` hint; `worktree_add` retry; `RUNNER_RULES` in every unit text (merge main before reviews, `;` rule, golden edits only with optional approval `golden_edits`, do not end the turn while a background run is pending).
8. Docs: rules (general and monorepo), AC150-AC155 in the spec.

## Alternative (rejected)
A new `Wr` wave unit after Tz: the handover forbids it (retire must precede Ts/T1 so traces, promise tests and locks describe the reduced plugin; the wave checker refuses anything before Tz). Also rejected: a new answer file or a panel for retire candidates (handover: keep it lean).

## Risks
- Unit texts of T0/Tq/post-gate units change (RUNNER_RULES); an interrupted `extend` resumed after the upgrade would see a rebuild mismatch. Mitigation: dfp-grade is finished and compliance is not initialised.
- New AC numbers can collide with another branch; merge `origin/main` before the reviews and recheck.
- Not built: closing unit inside the loop (closing checklist is a report section and docs).
