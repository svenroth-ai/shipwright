# Mini-plan - iterate-2026-11-30-compliance-hygiene

run_id: iterate-2026-11-30-compliance-hygiene (CHANGE, SIMPLIFY sub-mode, medium)

## 1. Files
- edit `CLAUDE.md` (pre-commit section -> pointer; Context duplicates dropped; Testing rationale -> pointer;
  Documentation Guide reflowed); edit `docs/guide.md` ("Bloat anti-ratchet" pre-commit row takes the installer
  behaviour, the RTM gate sentence, glossary + rule refs).
- new `plugins/shipwright-compliance/scripts/lib/_grade_dimensions.py`; edit `control_grade.py` (imports
  `score_dimensions`, re-exports `_DIFF_COV_WARN_THRESHOLD`).
- new `shared/scripts/lib/bloat_marker_write.py`; edit `shared/scripts/hooks/check_file_size.py` (imports
  `_write_marker_entry`); `docs/hooks-and-pipeline.md` hooks-registry row names the new module.
- new `shared/scripts/tools/verifiers/_changelog_heading.py`; edit `changelog_checks.py`.
- eight test files split (see the iterate spec's Design table), four `_`-prefixed helper modules;
  `docs/hooks-and-pipeline.md` selection-guards sentence names the new real-map test file.

## 2. Work breakdown
1. CLAUDE.md: move detail, keep each rule (AC-1). Check the AGENTS.md parity test and the standing-request test.
2. Production splits (AC-3): move whole functions; keep every old import path; run each module's own tests.
3. Test splits (AC-2): move whole decorated functions/classes; copy the module `pytestmark`; shared helpers into a
   `_` module; compare collected ids per original file before/after (same set); ruff.
4. Re-scan H1; full F0 over every reachable unit.

## 5. Test strategy
No new tests (behaviour-preserving; the gate is "same tests, same results"). Evidence: before/after collected-id
diff per split file (all equal), each module's existing tests, F0 over the selected units, ruff, `verify_local.py`.
`behavior_snapshot.py` is not used: it compares node ids, which a file split changes by construction, and one pytest
process may hold only one test root.

## 6. Alternative approach
- Add baseline entries for the eleven files instead of splitting them.
- Trim each file just under the limit (delete comments / blank lines) instead of a cohesive split.
- Split `test_gh_stub.py` in this PR by also listing the new file in the infrastructure-test catalog.
