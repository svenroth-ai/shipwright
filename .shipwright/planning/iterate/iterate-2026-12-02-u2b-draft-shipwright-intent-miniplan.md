# Mini-plan: u2b-draft-shipwright-intent

Run ID: iterate-2026-12-02-u2b-draft-shipwright-intent (campaign intent-pyramid, unit U2b)

## Work breakdown
1. Hook fix: new `shared/scripts/lib/intent_active_root.py` (reads `<main_root>/.shipwright/iterate_active/<session>.json`, trusts it only for an existing worktree under `<main_root>/.worktrees` holding an intent.md, else the cwd tree); one call in `intent_confirmation_hook.handle_payload`. Tests first: `shared/tests/test_intent_confirmation_active_root.py` (16 in-process tests, no process spawns).
2. Content: `.shipwright/planning/intent.md` (3 INT, 4 NG, 7 CAP, 11 SCN, all `assumption`), `Capability` column filled for all 24 FRs in the one FR table of `01-adopted/spec.md`, `## Scenario paths` as its own section.
3. AC71 on FR-01.11 (pre-build AC record, auto mode).
4. CLAUDE.md ownership sentence: the record rule applies to `confirmed` elements; `assumption` elements are freely rewordable.
5. docs/hooks-and-pipeline.md: one sentence on which tree the record goes to.
6. Evidence: gate P on the real files, page + capability map rendered by code, builder dialogs (call 1 + a hand-written call 2 of boundary questions + the FR-01.23 split question).
7. Stop 2 (operator), then records committed, status flips only where a verified accept record exists, F0, review cascade, ADR drop, F11, push.

## Test strategy
In-process tests only (campaign test cost rule): 16 new tests, ~1 s. The convergence test already uses `columns_of_canonical_header`. F0 selects by diff.

## Alternative approach considered
Resolve the tree in the hook by running git (main root via `git rev-parse`): rejected, spawns a process per dialog and a pure path rule is enough because worktrees live under `<main_root>/.worktrees`.
