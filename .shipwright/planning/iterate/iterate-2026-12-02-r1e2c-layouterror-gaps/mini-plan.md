# Mini-plan: R1e-2c
1. Adopt seeder: `_drops_layout` raises `SystemExit` with the fix text on `LayoutError`.
2. Orchestrator events: `_run_id_of` says and returns `unknown-run`; `_say_refused` reports a non-zero recorder exit.
3. Teardown: `absorb_wt_drops` and `_seal_drops` ask `layout_fault` first.
4. Audit: partial run without A refuses on a faulty audit config.
5. SessionStart: sweep all moving keys.
6. Inventory test with `PROPAGATES` (91 files, grouped V/L/T by role).
7. `shared/scripts/hooks/` sensitive path + test.
8. Docs (`hooks-and-pipeline.md`), BRIEF 17.
Tests: one case per item in the shared and plugin `test_layout_error_handling.py` files; the inventory test; F0 full in WSL.

Negative/boundary cases: recorder exit 0 silent, non-zero keeps the JSON fix text; `--only` without A refuses, with A runs; SessionStart: a fault in a non-run-config file is told to the model, one odd file does not silence it; inventory: comment mention and `except LayoutError: pass` do not count; sensitive path: `shared/scripts/hooks/x.py` yes, `hooksnot/` no.
