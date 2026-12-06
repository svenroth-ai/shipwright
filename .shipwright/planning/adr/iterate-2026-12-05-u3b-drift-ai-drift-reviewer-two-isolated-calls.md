# Drift reviewer: two agreeing readings of two isolated calls, run on every change (intent pyramid U3b)

Run `iterate-2026-12-05-u3b-drift-ai`, campaign intent-pyramid unit U3b, brief rev 11 section 5 (layer D4). Calibration for the operator: `.shipwright/planning/iterate/iterate-2026-12-05-u3b-drift-ai/calibration.md`.

## What was built

- `shared/scripts/lib/ac_drift_review.py`: the flow in code. Call 1 (`back_translate`) gets only the criteria; call 2 (`compare`) gets the summary, the requirement, its capability, the other capabilities and the non-goals. Closed answer shapes, ids and lengths checked, one retry, then `not_checked`. The card fields (source `drift`, severity `low`, dedup `drift:<FR>:ac-theme`).
- `shared/scripts/lib/ac_drift_review_model.py`: one fresh `claude -p --model sonnet` process per call (no tools, no MCP, no settings, empty directory), reusing the Opus review leg's binary lookup and env scrub.
- `shared/scripts/lib/ac_drift_review_inputs.py`, `shared/scripts/tools/ac_drift_review.py`, `plugins/shipwright-compliance/agents/ac-drift-reviewer.md` (the instructions, single source), docs.

## Decisions

- **Isolation by process, not by prompt.** Two processes, each with only its own input; call 1 never sees the requirement name, description, id or capability (a test asserts the input text). Option B (one call) was rejected: a model that sees the requirement summarises criteria in its words and hides the drift (the brief's rule; one external reviewer would simplify to one call, rejected for that reason).
- **Fallback chosen up front: cosmetic, continue with a warning.** A failed or invalid call gives `not_checked` with the reason, no card, exit 1. Reason: the only thing a wrong answer can do is create or miss one information card; nothing is split or edited from it. Note (doubt review): D1 does not route most seeded drifts (only FR-01.01 of the five known), so a missed case is not caught by the code check; the "when unsure answer consistent" bias rests on false alarms costing a person's time, not on D1 as a safety net. The tool exits 1 when a card could not be written (second round).
- **Flagged criteria are code's.** The model names a theme, never ids; a requirement D1 did not route has none (the card then says so).
- **Agreement rule (operator decision, second round).** One reading (two calls) never writes a card: a second, independent reading must also say `drift` and name the same theme, decided by code (same capability or non-goal id, or at least half of the shorter theme's content stems shared). A theme named by one reading alone is dropped. The second reading runs only after a first `drift`.
- **Wired into iterate on every change (operator decision, second round).** `ac_drift_review.py --changed-since <base>` runs at F1 (step F1b in `references/F1.md`) for the requirements the change touches: spec criteria added, reworded or removed, the iterate record, FR ids in the diff outside `.shipwright/`; at most 12, cards with severity low, never blocking. No hook and no phase validator: a skill step. Rejected: routing only by D1 (it reached 1 of the 5 known cases), the whole inventory (cost, noise). Limit: a drift already in an untouched requirement waits for the next touch.
- **Intent status.** An element not `confirmed` reaches call 2 labelled "(not confirmed by the operator)" and is a hint only (internal plan review).
- **Dedup on fixed data, no recency window.** One card per requirement while open or after an operator decision, so a dismissed card also hides a later, different theme on the same requirement (a trade-off, named; the other drift producers key on a fixed finding such as a path, this one on the requirement while the theme varies, so a dismissal is broader here). The D3 merge with I10 stays in I11; the card stands alone.
- **Do not spawn the agent directly.** The same file is registered as a plugin subagent (`tools: Read`, `model: inherit`); a direct spawn has none of the process isolation. Only the tool is the supported route (doubt review).
- **The agent lists `tools: Read`**: an empty tool list is undocumented for plugin agents (docs read 2026-12-05). The CLI route runs with no tools at all.
- **Codex bundle not extended** (being removed).

## Review findings and what was done

External plan review (glm approve, openai revise) and architecture review (glm approve, openai revise): `external-plan-review-raw.json`, `architecture-review-raw.json` in the run folder. Accepted and done: calibrate with `--fr` on clean controls (done, 66 requirement-runs), treat the model summary as untrusted in call 2, a test that the tool writes only triage and the evidence file and never touches `intent.md`, exit codes stated in the tool and docs. Rejected with reason: one call instead of two (the brief's isolation; the calibration shows the summary names each subject separately); a production entry point (the operator decides wiring at Stop 3); refreshing a card whose evidence changed (same dedup behaviour as the other drift producers).
Internal arms (opus): `architecture-internal-reviewer` approve with findings (card from fixed data, "not assessed" on failure, confirmed-only intent, only routed requirements by default: all done); `opus-plan-reviewer` approve with changes (confirmed/assumption handling: done, with tests; repeat runs: 3 final runs; private-name imports: guarded by a non-stubbed process test and the runner test's monkeypatch; markdown escaping of card text: left to the triage readers, as for every producer).

## Measured, second round (calibration.md, "Second round")

- Fresh sample FR-01.10 to FR-01.26 (17 unlabelled requirements, 45 calls): 4 cards, all 4 read as misfiled criteria on reading (0 false alarms on reading; strict worst case 4 of 17 = 24 percent; the doubt review found a stemming bug that had hidden the fourth card, FR-01.11, now fixed and replayed). Known cases: 15 of 15 runs agreed (5 cases, 3 runs), the adversarial one 3 of 3. "Touched by the diff" reaches 5 of 5 known cases when the change adds their criteria and 0 of 5 when it touches only other requirements; FR-01.01's 9 real introducing commits: 9 of 9.
- Not solved: replay of the earlier runs shows stable false alarms on short descriptions (FR-08.02, FR-08.03, FR-09.02 agree in every pair; 3 of 16 clean-labelled or control requirements).
- Acceptance criterion (replaces "names the profile/rules theme for FR-01.01, no finding on clean FRs"): the reviewer finds the known deviations (FR-01.01 profile and rules theme and the four seeded ones) in 3 of 3 runs, and on a fresh sample of 17 real requirements at most 4 get a card (strict false-alarm count 4 of 17 = 24 percent), none of them a false alarm on reading. The 24 percent is the measured figure, not a target; if it is too high for the operator, the fallback is the wording "a false alarm costs one low-severity card".
- Also from the doubt review: the dedup key is one card per requirement for its lifetime (a dismissal hides a later, different misfiling of the same requirement; accepted, the other drift producers behave the same); after a change the reviewer is not applicable without a usable `intent.md` (that setting was never measured); an overall deadline (480 s) and a circuit breaker after the first transport failure bound the wall time; an `intent.md`-only change triggers no review.

## Honest limits

- Calibration: seeds 12 of 12 and FR-01.01 3 of 3, but 4 of 11 clean-labelled requirements flagged at least once (two look like real extra drift, two are noise) and the clean control FR-09.02 every time. Answers vary between runs. Requirements with a one-line description draw the most false alarms.
- The held-out sets were seen in earlier rounds before the prompt was frozen; their counts are not independent evidence.
- The spec impact is `none` (an advisory tool, no requirement behaviour changed; no AC added, so no FR-01.10 criterion was written above the criteria U6d adds).
