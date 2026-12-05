# Mini-plan: U3b drift AI (D4)

Goal: once the code layer (D1) routes a requirement whose acceptance criteria talk about another subject, a model says what the criteria are about and whether that fits the requirement, its capability and the non-goals; a finding becomes one information card in triage.

Changes
- `shared/scripts/lib/ac_drift_review.py`: the two-call flow in pure code. Call 1 `back_translate` sees only the criteria (no id, name, description, capability) and returns a summary; call 2 `compare` sees the summary next to the requirement, its capability, the other capabilities and the non-goals and returns a closed shape. Code validates both (shape, lengths, ids exist, rules between fields), one retry, then `not_checked` (no card). Builds the card fields (source `drift`, severity `low`, dedup `drift:<FR>:ac-theme`). Flagged criterion ids come from D1, never from the model.
- `shared/scripts/lib/ac_drift_review_model.py`: one fresh `claude -p --model sonnet` process per call (no tools, no MCP, no settings, empty cwd), reusing the Opus review leg's binary lookup and env scrub.
- `shared/scripts/lib/ac_drift_review_inputs.py`: catalog and intent from a project, or from a U3a fixture.
- `shared/scripts/tools/ac_drift_review.py`: CLI (routes by D1 or `--fr`, `--dry-run`, `--emit-triage`, `--evidence`, exit codes 0/1/2).
- `plugins/shipwright-compliance/agents/ac-drift-reviewer.md`: the instructions for both modes (single source; the CLI feeds its body to the model), `model: sonnet`.
- Tests: 37 in-process on the lib and runner (stub model, stubbed subprocess), 8 on the tool (fixtures, real triage store in a temp dir).
- Docs: `docs/hooks-and-pipeline.md` new section, `docs/guide.md` one sentence on I11.
- Calibration: real calls on the U3a fixtures, evidence kept in the iterate folder, plain page `calibration.md` for Stop 3.

Fallback (chosen up front): model failure or invalid answer is cosmetic (a card is information, nothing acts on it): continue with a warning, exit 1, no card.
Test strategy: validators table-driven; flow with a stub (isolation of call 1 asserted on the input text); runner with a stubbed subprocess (argv has `--model sonnet`, `--tools ""`, data on stdin only); tool: card written once, second run `duplicate`, foreign tree gets no card.
Risks: model answers vary between runs (measured, reported in the calibration); prompt-injection through criterion text (fenced data, closed answer shape); first run cost (about USD 0.03 per requirement).
Alternative considered: one call that sees criteria and requirement together; drops the isolation the brief asks for, so rejected by the brief itself.
