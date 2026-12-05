# ADR (iterate-2026-12-05-u6a2-test-evidence-merge): test-evidence.md stays, as per-requirement drill-down plus real full-suite runs

Campaign intent-pyramid, unit U6a2. Spec: `.shipwright/planning/iterate/campaigns/intent-pyramid/sub-iterates/U6a2-test-evidence-merge.md`; acceptance criterion FR-01.10 AC19.

## Decision
`.shipwright/compliance/test-evidence.md` keeps its path and provenance header (`Generated`, `Source-State`, `Consistency-audit`, the `Test-Evidence-Phase` stamp). Its body becomes: Summary, `Per-Requirement Drill-down` (only when work events are recorded; rendered from the RTM's own `build_rows`, so status words cannot disagree with the RTM; adds skip-aware result, unit/integration/e2e layer state from the traceability manifest, event count and Last verified linking into the RTM), `Full Suite Runs` (test_run events, or a synthesis limited to real full suites) and code-review evidence. The per-event `Test Progression` table is removed: the RTM's folded Verification Timeline carries that history.

## Reader inventory (every one stays green)
No reader parses the body; all use the path or the header. Pinned by `shared/tests/test_test_evidence_readers_inventory.py` (path still named in each reader, file still in `DERIVED_MDS`) and `plugins/shipwright-compliance/tests/test_test_evidence_readers.py` (real generator output, header consumers survive a replaced body). Readers: `phase_validators_late.py` (exists), `test_evidence_phase_source.py` and `verifiers/test_evidence_phase.py` (I2 header stamp), `verifiers/iterate_compliance.py` (W3 Source-State), `audit_staleness.py` (strips headers), `_control_block.py` and `compliance_report.py` (link text), `pr_review_skip_safety.py` (names the file only in a comment, split over two lines, not a body reader), adopt `dry_run_reporter.py`/`adr_seeding.py`, `churn_merge.COMPLIANCE_MDS`, `derived_snapshots.DERIVED_MDS`; `artifact_migrations.py` moves the directory as a whole. Snapshot lists are unchanged because the file still exists.

## WebUI: what a later WebUI iterate must tolerate before the file may be dropped
The WebUI (`server/src/core/shipslog-docs-reader.ts`, `COMPLIANCE_DOCS`) only lists the file by name and skips a missing file silently; it never parses the body. e2e A16 and A16b seed their own stub body for `test-evidence.md` and assert five compliance documents. To drop the file later: (1) change A16/A16b to expect the list without it, (2) remove the `COMPLIANCE_DOCS` row, then (3) in one Shipwright iterate drop the `phase_validators_late` requirement, I2/W3, the three snapshot lists and the adopt seeding. This repo did not touch the WebUI; the "webui e2e green" part of the Done-when is therefore reported as not done from here (the unchanged path and the body-agnostic fixtures are the evidence that it cannot break).

## External-Plan-Review-Findings
| Finding | Disposition |
|---|---|
| WebUI reader not inventoried (glm, openai) | accepted-and-fixed: inventory and drop conditions documented from the WebUI source |
| Body-independence unproven (glm) | accepted-and-fixed: header-reader test with a replaced body |
| Half-of-largest heuristic is not proof of a full suite (glm, openai) | accepted-with-limit: no explicit full-suite marker exists on events; heuristic documented and pinned (single run, 60% partial listed, 49% left out). Proper fix: an explicit marker on the event (open follow-up) |
| All-skipped and no-event rows (glm) | accepted-and-fixed: tests added |
| Review gates (ADR, cascade, F11) absent from plan (openai) | accepted-and-fixed: they are run |

## External-Code-Review-Findings
| Finding | Disposition |
|---|---|
| Missing space in table cell; unescaped status | accepted-and-fixed |
| Drilldown import relied on test_evidence side effect | accepted-and-fixed: own path bootstrap |
| Layer glyph vocabulary unpinned | accepted-and-fixed: manifest-fed test |
| Drill-down gated on work events | superseded: the drill-down is rendered only with recorded work events, see the final-head addendum |
| Stray doc line | accepted-and-fixed |
| Explicit suite-scope marker (openai, high) | rejected-with-reason for this unit: needs a producer change on every work event (record_event), out of U6a2 scope; limit documented |

## Architecture Review
Both external reviewers approved option A (keep the file, change contents). The internal reviewer also approved, asking to keep the drill-down on the RTM's own data (done) and to settle an explicit full-run signal (follow-up).

## Final-head review addendum

**Full-suite filter rests on two outliers (rebuttal, kept as is).** The half-of-largest cutoff only separates full from subset runs because this repo's own event log carries two very large runs (`shipwright_events.jsonl` line 1180: 47986 tests, line 1077: 41736 tests) that set the maximum. On a repo without such outliers a partial run above half of the largest run is still listed. This stays: the filter is the same shared predicate the dashboard headline already uses (`_latest_suite.FULL_SUITE_FRACTION`), a second rule would let the two disagree, and the rendered note now says only that runs below half of the largest recorded run are left out. The real fix is an explicit full-versus-diff marker on the `work_completed` tests block, written by F0; that is a follow-up and is not part of U6a2. The limit is pinned in `test_test_evidence_full_suites.py::test_a_large_partial_run_is_a_documented_limit`.

**Fixed after review.** Drill-down only with recorded work events (the legacy body keeps its own sections, so no "Never verified" beside passing results); one layer index shared by `build_rows` and the drill-down; a present but unrecognised layer coverage value renders unknown, an absent layer renders n/a; `layer_problems` and `layer_states` follow one rule on a colliding id. New staleness inputs of the body are documented in `docs/hooks-and-pipeline.md`.

**Residual FAIL beside Tested (rebuttal).** A `work_completed` event with an explicit skip count and a residual (`total - passed - skipped > 0`) renders `FAIL (n failed)` in the drill-down Result cell, exactly as FR-01.10 AC12 pins (`test_skipped_tracking.py`) and as the D4 detective flags it. No write guard forbids it (`tests_block` only requires `passed + skipped <= total`), so the cell can sit beside the RTM status Tested. Rewording the cell to hide it would contradict AC12 and D4. The honest repair is that `build_rows` names a recorded residual failure in the status, together with a change of the RTM LEGEND sentence "a gap to the total means skipped tests, not failures".

**Follow-ups (not yet filed, no triage card exists):**
1. `build_rows` names a recorded residual failure in the status, and the RTM LEGEND sentence "a gap to the total means skipped tests, not failures" is reworded to match.
2. An explicit full-versus-diff marker on the `work_completed` tests block (written by F0), so the full-suite filter no longer rests on the half-of-largest heuristic.

