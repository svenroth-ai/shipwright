# Mini-plan: U6c release drift sweep and grade "not applicable"

- **Run ID:** iterate-2026-12-05-u6c-release-grade
- **Type:** feature (campaign `intent-pyramid`, unit U6c; spec: the unit's sub-iterate spec)
- **Complexity:** medium (declared by the campaign brief; the classifier says small, the floor only rises)
- **Spec impact:** MODIFY FR-01.10 (new AC21) and FR-01.18 (new AC09); no new FR (FOLD: both complete an existing function)

## Goal

1. `release.py prepare` runs the drift sweep (the audit's I11 code layers, read-only) once and reports the requirements it routed
   as information. It can never stop or change a release.
2. The grade says, in every readable form, that intent is "not applicable" for a repository without `intent.md`, never a 0 and
   never a field (the WebUI renders the report model field for field).

## Files

| File | Change |
|---|---|
| `shared/scripts/tools/intent_drift_sweep.py` | new: read-only CLI over `group_i_drift`, one JSON answer, exit 0 |
| `plugins/shipwright-compliance/scripts/audit/group_i_drift.py` | edit: `drift_sweep()` returns `(status, detail, routed)`; `drift_report()` keeps its pair |
| `plugins/shipwright-changelog/scripts/lib/release_drift_sweep.py` | new: runs the tool through the injected runner, shape-checks, builds the notice |
| `plugins/shipwright-changelog/scripts/lib/release_prepare.py` | edit: one call after the run state is saved, `drift_sweep` key, notices |
| `plugins/shipwright-grade/scripts/lib/intent_note.py` | new: the two sentences and the existence check |
| `plugins/shipwright-grade/scripts/lib/render_{terminal,markdown}.py`, `html_report.py`, `scripts/tools/grade.py` | edit: optional `intent_note=` keyword; absent = byte-identical |
| `.shipwright/planning/01-adopted/spec.md` | FR-01.10 AC21, FR-01.18 AC09 |
| `docs/hooks-and-pipeline.md` | the sweep (changelog) and the grade line |
| tests | `shared/tests/test_intent_drift_sweep.py`, `plugins/shipwright-changelog/tests/test_release_drift_sweep.py`, `plugins/shipwright-grade/tests/test_intent_note.py` |

## Work breakdown (test first for every step)

1. Grade: `intent_note` + renderer keyword + `grade.py` wiring. Tests: both sentences, a directory and an out-of-repo symlink are not an intent,
   each renderer byte-identical without the note, CLI shows it in terminal/markdown/html and not in JSON, declaring an intent moves no score.
2. `group_i_drift.drift_sweep` triple; `drift_report` unchanged (existing I11 tests stay green).
3. `intent_drift_sweep.py`. Tests (subprocess): routed FR on the shipped drift fixture and nothing written, declared intent, no requirements = skipped,
   missing sibling plugin = unavailable exit 0, missing root = exit 2.
4. `release_drift_sweep` + `prepare` wiring. Tests (injected runner): argv, timeout, order (after `tag-check`), notice, 8-id cut, eight unusable-answer
   shapes = `unavailable` + release goes on, skipped says nothing, early stop never runs it, detail cap.
5. Golden traces: run the whole `tests/golden` root. The trace records repository state and a fixed set of `prepare` fields, so a read-only sweep must not move one.
6. Spec ACs, docs, ADR (decision drop), changelog drop, F-phases.

## Test strategy

Unit/L1 as above; real subprocess for the tool; the golden harness runs the real `release.py prepare` (CLI driver) in scratch repos, so it exercises the
real tool end to end (`uv run` in a scratch repo without compliance specs: sweep answers `skipped`).

## The `intent-report.json` question (inherited from U6b)

Decision: the release path neither produces nor commits it, and the seven-file refresh set stays. Reasons: (a) the sweep reads `spec.md` and `intent.md`
directly, nothing on the release path reads the report; (b) the only reader (`read_intent_report`, the WebUI view) returns `None` for an absent file, which is the documented
"compliance has not run yet" state, so a fresh clone is a defined state, not a break; (c) committing it would make a derived, run-written file a merge-conflict surface and needs
the fixpoint claim `EXCLUDED` says nobody made (`compliance_refresh.py`). Revisit only when a reader needs it on a fresh clone.

## Alternative approach (considered)

Call the audit (`run_audit.py --only I,P`) from prepare. Rejected: it writes `audit-report.*` and records a tracked audit run (`record_audit_run`), which dirties the tree the release's clean-tree
check compares against and would claim a cross-check that was only partial.
