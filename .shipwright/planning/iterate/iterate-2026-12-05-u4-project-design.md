# Iterate Spec: u4-project-design

- **Run ID:** iterate-2026-12-05-u4-project-design
- **Type:** feature
- **Complexity:** medium
- **Status:** draft

## Goal
The project phase asks for the product's intent before any requirement (intent, non-goals, capabilities, key scenarios), writes it as `intent.md` through code, lets the person read it on a page and decide its text in two dialogs, and ends with a short capability summary plus the page link. Design flows name the key scenario they realise.

## Acceptance Criteria
- [ ] FR-01.02/AC16: the project phase writes the product intent (purpose, non-goals, capabilities, key scenarios) before the first requirement exists; every requirement names the one capability it serves; nothing in the intent counts as confirmed until the person accepted that exact text.
- [ ] FR-01.02/AC17: the person is pointed to a readable page with a one-line-per-capability summary instead of the project structure text, decides the intent in two short dialogs, and the phase ends by showing the same summary and the page link.
- [ ] FR-01.04/AC15: each design flow names the key scenario it realises; a flow naming none, or one the intent does not have, is reported as a warning without stopping the design.
- [ ] Unit spec Done-when: the project skill on two test briefs writes an intent that audit group P finds green before any requirement and ends with the summary and the link. Pinned by `test_group_p_project_briefs.py` (two briefs, real group P, the real writer tool) and `test_intent_first_prompts.py` (step order, commands, template header, summary and link in the final banner).

**Pre-build AC record (Step 2a):** see `ac-record.jsonl` of this run.

## Spec Impact
- **Classification:** modify
- **MODIFY:** FR-01.02 gets AC16 and AC17 (intent first; page, dialogs, summary), FR-01.04 gets AC15 (flow names its scenario).
- **ADD:** none. **REMOVE:** none.

## Out of Scope
- Adopt (U5), the report rework (U6), the Codex bundle (being removed later, not extended). Gate P blocking (U11): the new project check is a WARNING.
- A code check that a new FR of an Extension names a capability of an existing `intent.md` (prompt rule only; U5/U11). Cross-cutting requirements: pick the one primary capability.
- The recorded confirmation hook itself (U2a1/U2b-2): this unit calls it, it does not change it.

## Design Notes
No UI. Prompt text in the project skill (Step 1b new, Step 4 and Step 8 changed), one writer tool, one summary renderer, one project-phase check, a scenario tag for design flows.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `intent_write.py draft` (`lib/intent_draft.py`) | `intent_parser`, the confirmation builder, gate P | `intent.md` (canonical writer) |
| `intent_write.py confirm` | F11 `check_intent_confirmation` (records written by the hook) | `intent.md` status vs `.shipwright/intent-confirmations.d/*.jsonl` |
| project skill's FR-table template | `fr_table_reader`, gate P, `check_intent_first` | markdown table with `Capability` column, `## Scenario paths` |
| design flow `<!-- Scenario: SCN-nn -->` | `screen_registry.scan_designs_dir`, `check-design-gates --gate flows` | HTML comment |

Round-trip probe: draft -> hook-written records -> confirm -> F11 rule (`evaluate`) is run in `test_intent_project_phase.py` with the real hook; draft -> group P in `test_group_p_project_briefs.py`.

## Confidence Calibration
- **Boundaries touched:** the four above.
- **Empirical probes run:** real hook + `confirm` (flips only what was recorded, drops an unticked non-goal, leaves an edited element), two briefs through real group P, a seeded gap gives exactly P1 and P2, the template header equals the canonical one.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | 1 | draft assigns ids, forces `assumption`, refuses bad input, keeps confirmed text | tested | test_intent_project_phase.py PASSED |
  | 2 | confirm flips only recorded and current elements, drops unticked non-goals | tested | test_intent_project_phase.py PASSED |
  | 3 | summary: one line per CAP, page written, link is its path, byte-identical | tested | test_summary_has_one_line_per_capability_writes_the_page_and_names_it_as_the_link PASSED |
  | 4 | check_intent_first green / not applicable / each seeded gap | tested | test_intent_first_* PASSED |
  | 5 | two briefs gate P green, template, step order, commands exist | tested | test_group_p_project_briefs.py, test_intent_first_prompts.py PASSED |
  | 6 | flow scenario tag and warnings | tested | test_a_flow_names_its_key_scenario_and_a_flow_without_one_is_only_a_warning PASSED |
  | 7 | the live two-dialog conversation in a real session | untestable | requires-interactive-tty |

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run shared/scripts/tools/intent_render.py --summary` on a project written with `intent_write.py draft`
- **Evidence path:** `.shipwright/runtime/intent-page.md`
