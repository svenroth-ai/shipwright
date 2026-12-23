# Mini-plan (run_id iterate-2026-12-23-visual-review-chain)

## Files
- `plugins/shipwright-iterate/scripts/hooks/runner_spawn_guard.py` + `tests/test_runner_spawn_guard.py` (edit)
- `plugins/shipwright-iterate/skills/iterate/references/campaign-step-3-7-internal-reviews.md`, `docs/hooks-and-pipeline.md` (allowed list)
- `shared/scripts/lib/iterate_visual_evidence.py` + `shared/tests/test_iterate_visual_evidence.py` (edit)
- `plugins/shipwright-iterate/agents/visual-reviewer.md` (limit)
- `shared/templates/browser-verify.ts.template`, `shared/scripts/playwright_setup.py` (edit)
- `shared/tests/test_playwright_setup_browser_verify.py` (new)
- `.shipwright/planning/01-adopted/spec.md` (two ACs under FR-01.11), changelog drop

## Steps (each test first)
1. Guard: add `visual-reviewer` to `ALLOWED` (normal cap 3); deny text for it: report `status:"failed"`,
   reason `visual_review_blocked`. Tests: allowed, 4th denied, deny text, the agent name matches the agent file,
   plus an integration test running the hook as a subprocess with the real payload shape.
2. Messages: `_text_problem(label, value)` returns empty/not-text/too-long with numbers; per view report missing
   and unexpected keys. `NOTE_LIMIT = 500` is the one constant; a test checks the agent prompt names that number.
3. Template: import `chromium` and type `ConsoleMessage` from `@playwright/test`; `err: Error`.
4. Setup: `_SUPERSEDED_VERIFY_SHA256` (hashes of earlier shipped templates, LF-normalised); an existing file with
   such a hash is overwritten and reported in `actions`. A test pins that the current template is not in the set.
5. Empirical probe: `tsc --strict` on the new template in a scratch project.

## Test strategy
pytest in the three affected roots; no UI change in this repo.

## Alternative approach (rejected)
Write the helper into an ignored folder outside the TypeScript scope. Rejected: `browser_verify.py`, the build and
test skills all read `e2e/browser-verify.ts`; moving it touches far more than the two defects in the file.

## Review additions
- Integration test (subprocess hook with real payload, isolated git cwd): `plugins/shipwright-iterate/tests/test_runner_spawn_guard_integration.py`.
- Deny text for the reviewer: `status:"failed"`, `error` starts `visual_review_blocked:`; fallback section gets the same exception.
- `_text_problem` also for screen `state`/`route`; all faulty fields of a verdict in one message.
- Setup cases: absent; old copy LF; old copy CRLF; edited old copy; current copy; non-UTF-8 file (compare bytes).
- `visual-review.md`: a refreshed `e2e/browser-verify.ts` belongs in the commit.
