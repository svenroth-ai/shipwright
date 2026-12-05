# The intent report: page one of the dashboard and a published intent-report.json

## Decision

The compliance dashboard opens with page one (at most 40 lines, kept by a line budget the renderer is handed): the grade line with the contradiction under it computed by code, one verdict sentence, a capability table (scenarios proven, requirements covered, open gaps) and the capabilities that need attention. The control block, security, quality (bloat) and review sections are folded; the notes on how the report is computed are the footer. The same numbers are written as `.shipwright/compliance/intent-report.json` in a published shape (`shared/schemas/intent_report.schema.json`, `report_version` 1, additive) and read through `shared/contracts/compliance.py` (`read_intent_report`).

Computed by code, tested: the grade-line contradiction (a good letter over a stale, failed, partial, never-run or unreadable cross-check, or a dimension with a gap), the counts, the 40-line bound for 1, 3, 9, 25 and 100 capabilities and on this repository (31 of 40 lines), and the shape.

## Architecture review

Verdicts on the architecture brief: glm revise, openai reject, internal reviewer revise. Both external reviewers recommended option B: page one now, and defer the JSON, the schema, the contract reader and the snapshot-list registration until the WebUI reads the data. In their words: "the JSON snapshot should wait until the WebUI needs to consume it", and "publishing the schema before a consumer exists freezes the shape prematurely".

Rebuttal, recorded by the orchestrator and kept: the operator's brief (section 9, row U6b) names `intent-report.json`, the published shape, the contract and the `contracts/compliance.py` reader as the unit's scope. The consumers (the WebUI, unit U9, and leadwright, unit U10) are planned units of this same campaign, so the schema is a promise to a known, scheduled consumer and not a speculative one. The contract is additive (a reader ignores unknown keys, a change of meaning bumps `report_version`) and documented in `docs/hooks-and-pipeline.md`. Page one ships regardless. Option B stays the honest alternative: it would have saved the schema, the reader, the drift test and the registry invariant, and bought a shape informed by a real consumer.

The internal architecture reviewer's conditions were met: page and JSON come from one computed model (`build_report`), the version is explicit, and the degraded cases (never run, no intent, a capability with no scenario) are named and tested.

## Decisions inside the unit

- `INTENT_REPORT` is in `DERIVED_SNAPSHOTS` and not in `RESTORABLE_SNAPSHOTS`; a drift test pins that both lists name it as decided. It is also in `BEST_EFFORT_CARRY`.
- It is gitignored (canon rule in the template and the framework block) and listed in `compliance_refresh.EXCLUDED`. The operator-pinned seven-file `REFRESH_SET` is NOT widened.
- Write order: both outputs are rendered and the report is checked against its published shape before either file is replaced; then `dashboard.md` and after it `intent-report.json`, each through `durable_atomic_write`. Both carry the same `generated` stamp.
- An `intent.md` that parses but breaks its schema (a bad status word, an unpadded id) is not applicable: the grade line stays, there is no table and no report.

## Open question for U6c

Whether the report must be committed on the default branch. Today it is gitignored and regenerated with every compliance run, so a fresh clone has none until compliance runs. Committing it means widening the seven-file refresh set, which is the operator's decision and ripples into the release traces.

## Not done

- Scenario `capabilities` in the JSON list every capability id from the FR tables, including ids `intent.md` does not declare; capability counts are unaffected (low, accepted).
- `group_e`'s snapshot-audit `--fix` still rewrites only `dashboard.md`; the next compliance run rewrites both (low, accepted).
- A failed report write (a Windows lock) or a failed delete of a stale report is a stderr warning; `update_compliance` still reports success and carries no warning field (low, accepted: no gate reads the file). The contract reader does not detect a stale pair; consumers compare `generated` with the dashboard.
- `build_report` recomputes the grade, the RTM rows and the audit freshness that the dashboard sections also compute (one extra pass of file reads per run).

## External code review (openai, glm; both verdicts recorded)

- openai (revise), medium: reading order puts the grade line above the capability table. Kept as a judgement call: the grade line is the one line under the heading, the capability table follows directly as page one's first table; AC20 states this order.
- openai (revise), high: a scenario is reported as proven although part of its path does not resolve. Not a defect in this model: a scenario's path is the set of FRs that name it in their own table, so an FR that is removed cannot be on the path.
- openai (revise), medium: the reader returns a version-only file when nothing can be checked (no jsonschema, unreadable schema). Kept: writer and reader skip the same way, jsonschema is a declared dependency, and a reader that raised would stop a consumer for a reason unrelated to the file.
- glm (approve): five lows (FR ids unescaped in the attention line, the warning wording on the delete path, a narrow except, two test shapes). Accepted, no code change after the reviewed head.
- A first run of this review diffed against the moved origin/main with two dots and reported two reverts of unrelated merged fixes; those files are not in this branch's diff (three-dot diff). It was rerun and only the second run is recorded.
