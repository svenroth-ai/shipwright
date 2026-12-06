# Mini-plan: G12 panel unit Tq (campaign dfp-binding)

Goal: for tests no rule places (class candidate), a panel of three voices (internal agent, GPT, GLM) answers once per test in a fixed form. A test is proposed for removal only when all three say remove and a shared, code-side eligibility check still agrees on the merge tree. Everything else is "later". The record is sealed, append-only, hashed into the gate-1 check code.

## Work breakdown

1. `conversion_eligibility.py` (+ `_source.py`): recompute classes from source, refuse on frozen files, promise locks, names in workflows/conftest/scenario index, the last test of a module, generic-file and glob source reads, imported decorators, time-out.
2. `conversion_panel_dossier.py`: allowlisted dossier, secret and personal-data screen on source and AC text, prompt with the data fenced, strict reply schema.
3. `conversion_panel_record.py` / `_resolve.py`: sealed record, one answer per voice and test, wrong-dossier and late refusals, unanimity resolution, closed cause vocabulary.
4. `conversion_panel_auth.py` / `_voices.py` / `conversion_panel.py` + CLI: authorization read from origin/main only, append-only call ledger committed before each call, injectable transport, raw reply hashes.
5. Wiring: unit Tq after T0 (`panel_version.json` stamp), `extend` and gate hold handle Tq (merged, failed = "panel not run", legacy loop untouched), gate-1 section 7a, record in the check code, spawn guard allows `panel-voice` (cap 500), agent file.
6. Marks: `unittest.skip*` count as static skips (carry-over from G11 reviews).
7. Docs: decision D1 in both rules files and the programme brief; one new acceptance criterion.

## Tests

Named test per Done-when item of the brief (unanimity, split, missing/late/off-schema voice, second answer, wrong dossier, secret screen, authorization absent/no/branch-edited, budget, crash between dispatch and persistence, record edit after merge, resume, legacy loop, failed Tq); fakes only, no provider call.

## Risks

Over-refusal by the evaluator is intended (doubt shields). The panel never decides alone: a removal needs the evaluator on the merge tree as well.
