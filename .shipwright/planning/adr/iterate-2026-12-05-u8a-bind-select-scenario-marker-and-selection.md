# Scenario marker and per-change scenario selection

Run: iterate-2026-12-05-u8a-bind-select (intent pyramid U8a). Spec: `.shipwright/planning/iterate/iterate-2026-12-05-u8a-bind-select.md`.

## Decision
A pytest mark `scenario("SCN-xx")` binds a test file to one key scenario of `intent.md`. It is read from source (AST), never by importing. A reach graph follows the names a changed file carries through the code that names them (up to 3 hops, generic names ignored) to the marked tests. `select_scenarios.py` ranks the reached scenarios by nearest hop, then FR overlap, then spread, then cheaper run, then id, and takes at most 2 within 5 measured minutes. Dropped scenarios are listed with the reason. `--check` fails when marks, intent and config disagree. Nothing in F0 or the release path calls it yet.

## Measurement (20 squash-merged PRs of origin/main, today's bindings)
The cap and the budget hold by construction (max 0.34 min). The first replay reached 4 to 7 of the 7 bound scenarios on all 20, because every iterate's own bookkeeping files (`.shipwright/`, changelog drops) reached them; with those paths ignored, 11 of 20 reach more than 2 (so the cap truncates), 8 reach none and 1 reaches exactly one; 4 iterates carry files the reach cannot see (blind). The selection is a ranked shortlist, not proof of coverage.

## Frozen files
The golden release tests of shipwright-changelog are frozen by `golden.lock.json`; marking them needs an operator-approved delta. They carry no mark. SCN-03 is bound to the deploy release, health and rollback tests only.

## Internal reviews (opus)
- architecture-internal-reviewer: Ran yes, severity medium, takes option A. Findings fixed or disclosed: report reach numbers instead of a pass table (done), minutes can go stale (disclosed: `measured` records when and where), unknown diff gives an empty selection (exit 3 is its own code), one file one scenario (disclosed).
- opus-plan-reviewer: Ran yes, severity medium. Fixed: pass column removed from the history, rank by closeness first, blind files reported, history refuses unmeasured minutes, `check` flags minutes over budget, `load_config` rejects minutes of 0 or less. Disclosed: mark forms such as `from pytest import mark` are not read.

## External reviews
Plan review: glm approve, openai revise (closeness ranking fixed; the rest disclosed). Architecture review: glm approve, openai approve.

## Rejected
A hand-kept list of scenario to test files (drifts); extending the root-level F0 selection (blocking path, before any measurement); doing nothing.
