# ADR (iterate-2026-12-05-u6a2-test-evidence-merge): test-evidence.md stays, as per-requirement drill-down plus real full-suite runs

Campaign intent-pyramid, unit U6a2. Spec: `.shipwright/planning/iterate/campaigns/intent-pyramid/sub-iterates/U6a2-test-evidence-merge.md`; acceptance criterion FR-01.10 AC19.

## Decision
`.shipwright/compliance/test-evidence.md` keeps its path and provenance header (`Generated`, `Source-State`, `Consistency-audit`, the `Test-Evidence-Phase` stamp). Its body becomes: Summary, `Per-Requirement Drill-down` (rendered from the RTM's own `build_rows`, so status words cannot disagree with the RTM; adds skip-aware result, unit/integration/e2e layer state from the traceability manifest, event count and Last verified linking into the RTM), `Full Suite Runs` (test_run events, or a synthesis limited to real full suites) and code-review evidence. The per-event `Test Progression` table is removed: the RTM's folded Verification Timeline carries that history.

## Reader inventory (every one stays green)
No reader parses the body; all use the path or the header. Pinned by `shared/tests/test_test_evidence_readers_inventory.py` (path still named in each reader, file still in `DERIVED_MDS`) and `plugins/shipwright-compliance/tests/test_test_evidence_readers.py` (real generator output, header consumers survive a replaced body). Readers: `phase_validators_late.py` (exists), `test_evidence_phase_source.py` and `verifiers/test_evidence_phase.py` (I2 header stamp), `verifiers/iterate_compliance.py` (W3 Source-State), `audit_staleness.py` (strips headers), `_control_block.py` and `compliance_report.py` (link text), `pr_review_skip_safety.py` (names the index json only), adopt `dry_run_reporter.py`/`adr_seeding.py`, `churn_merge.COMPLIANCE_MDS`, `derived_snapshots.DERIVED_MDS`; `artifact_migrations.py` moves the directory as a whole. Snapshot lists are unchanged because the file still exists.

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
| Drill-down gated on work events | accepted-and-fixed: also rendered without events |
| Stray doc line | accepted-and-fixed |
| Explicit suite-scope marker (openai, high) | rejected-with-reason for this unit: needs a producer change on every work event (record_event), out of U6a2 scope; limit documented |

## Architecture Review
Both external reviewers approved option A (keep the file, change contents). The internal reviewer also approved, asking to keep the drill-down on the RTM's own data (done) and to settle an explicit full-run signal (follow-up).
