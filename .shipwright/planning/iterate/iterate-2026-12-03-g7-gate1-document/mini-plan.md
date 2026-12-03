# Mini-plan: G7 gate-1 document and the decisions file

Run: iterate-2026-12-03-g7-gate1-document. Campaign dfp-generator unit G7. FR-01.11; new ACs AC83 (the gate-1 document) and AC84 (the decisions file).

## Goal
`conversion_report.py gate1` renders one plain-language document from T0's four outputs, the requirements text and the findings file; `conversion_report.py decisions` validates the operator's one answer file. A newcomer can answer without knowing the programme's vocabulary.

## Approach
1. New `shared/scripts/lib/conversion_gate1.py` (render: inventory, promise list with the "fewer than half" count, truth table in words, pins, questions, findings, weight list, model runs and canary, how to answer) and `conversion_gate1_text.py` (glossary of the internal terms the document may use, a list of shorthand that must stay out of the body, and `plain_language_problems`, the check a test runs on a rendered document).
2. New `shared/scripts/lib/conversion_decisions.py`: `weight_rows` (the weight list: entries with no anchor, not shared, sorted by entry id, numbered W-01...; shared ones are returned apart and never offered), `template` (empty answers), `validate` (approvals yes/no, an intent per finding id, per weight row `action` keep | remove | remove_conditional and `intent` take along | later | no; a hook or any non-removable row can only be kept; remove_conditional needs `tp_test`; each answer repeats its entry id so a renumbered list is caught).
3. New CLI `shared/scripts/tools/conversion_report.py` (`gate1`, `decisions`); `--template` writes an empty answers file with exclusive-create, never overwriting.
4. Small additions to two existing G3/G5 modules (no growth problem, both far under the cap): `findings_disposition.titles` and `conversion_coverage.spec_ac_texts`.
5. Docs: a section in `docs/plugin-conversion-rules.md`; the gate-hold reference's step 5 names the real command (line-neutral).
6. Tests: shared root (document sections, weight ids and conditional rows, fewer-than-half, budget, plain-language check incl. tamper cases, template never overwritten, each wrong answer named, a changed weight list caught) and the iterate root (the shared tool reads exactly the folder and files T0 is told to write: the one test that ties the two trees together).

## Decisions taken (brief is normative; gaps resolved here)
- "Fewer than half" is counted over criteria with a test that names them today, because promise tests do not exist before gate 1; the document says so.
- `conditional` removal is offered on every removable row and chosen by the operator (nothing in code can tell that a gate only re-checks what a promise test proves); the operator names the planned test.
- Shared gates get a keep-only W row (changed after the plan review: brief section 3 needs every gate to appear with an anchor or as a W row; brief G5/G7 only forbid removing them).
- Approval `no` is valid input and reported, not an error: what a `no` stops is `extend`'s decision (G8).

## Risks
- Jargon creeping into the body from data (finding titles, section names) is out of the renderer's control; the check runs on the fixture and on the template text only.
- W-nn ids shift if T0's weight.json changes between renders; each answer repeats its entry id so validate names this.
- The promise-list wording read from the spec is only as plain as the spec's.

## Done when
A fixture test renders every section including the weight list with W-nn ids and conditional rows; the plain-language check passes and fails when a term is left unexplained; the decisions file validates when complete and names every gap otherwise.
