# Mini-plan - iterate-2026-11-30-f0-followups

run_id: iterate-2026-11-30-f0-followups (CHANGE, medium)

## 1. Files
- edit `shared/scripts/tools/run_test_suite.py` - select before the lease (`select_units`), `run_suite(selected=)`,
  lease weight from the selection, strip both F0 switches in `_exec`, print `skip_hint` after a failed gate.
- edit `shared/scripts/tools/suite_host_resources.py` - `selection_cpu_weight`, `f0_cpu_lease(weight=)`.
- edit `shared/scripts/tools/suite_selection.py` - `select_units`, `resolve(run_id=)`, rule 6 (AC units) in
  `resolve_selection`, `suite_selection_ac.py` in `SELF_PATHS`.
- edit `shared/scripts/tools/suite_selection_refs.py` - `RefIndex.test_files` (own tokens of `test_*.py`).
- new `shared/scripts/tools/suite_selection_ac.py` - `record_acs`, `ac_units`, `skip_hint`.
- edit `shared/scripts/tools/verifiers/_layer_coverage_evidence.py` + `layer_coverage.py` - `selection_skip_note`
  appended to hard and advisory gap text.
- edit `shared/scripts/tools/tests/conftest.py` - docstring: F0 strips its switches centrally; the guard stays for hand-typed runs.
- edit `shared/scripts/tools/ci_test_groups_gather.py`, root `pyproject.toml`, `uv.lock` - defusedxml.
- edit `shared/scripts/tools/tests/test_host_resource_lease_process.py`, `shared/tests/test_ensure_shared_cache_fanout.py`
  - event-driven waits.
- docs: `docs/hooks-and-pipeline.md` (Diff-driven unit selection row), iterate `F0.md` (one sentence) - withdrawn at F11: the local PR-review preflight blocks any edit under `plugins/*/skills/` for maintainer sign-off, and the behaviour is automatic (no agent action), so the docs row carries it alone.

## 2. Work breakdown
1. Lease width (AC62) - test: the CPU lease is requested at the selected width (2 for two serial units).
2. AC-aware selection + hints (AC63) - tests: a unit holding a tagged test of a frozen AC is selected (both id forms),
   an untagged AC adds nothing, an unreadable record adds nothing; `skip_hint` only on a failed gate with skips; the
   F11 cross-layer gap text carries the note for this run only and still fails.
3. Switch hygiene (AC64) - test: `_exec` hands neither switch to the process, the lease marker still goes down.
4. Defused XML (FR-01.17 AC09) - test: a DTD with entities and an external DOCTYPE are refused.
5. Flakes - reproduce the root causes (below), make the waits event-driven, keep every assertion.
6. shared/tests split - measure, replay the selection over history, decide.

## 5. Test strategy
Unit tests in `shared/scripts/tools/tests/test_suite_selection_ac.py` (new), `test_ci_test_groups_gather.py`,
`shared/tests/test_layer_coverage_selection_note.py` (new); the two rewritten flaky tests; F0 over every unit (the
selector's own files changed, so the selection runs everything).

## 6. Alternative approach
- Card 2 alternative: requirement-level selection (every unit with any test of the run's requirements).
- Card 4 alternative: a new test root for the repo-wide walker guards in `shared/tests`.
- Card 6 alternative: stdlib parse after rejecting `<!DOCTYPE`/`<!ENTITY` by text, no new dependency.
- Card 5 alternative: longer waits / retries.
