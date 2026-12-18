# Mini-Plan: review handback salvage and per-run pointer

1. `review_transcript.last_handback_message`: last handback of the final turn, unchanged.
2. Hook: handback outranks final text; write bytes.
3. `run_pointer_by_run.py`: write, path, retire; `write_run_pointer` writes the copy; prune loop covers both dirs.
4. `review_unit_root`: fall back to the per-run copy with the same checks.
5. Fast check counts only `*.json`; retirement and confirmation teardown remove the copy.
6. Tests: hook end to end, negative trust cases, pointer composition, fast path, prune, retirement.
7. Docs: three lines in `docs/hooks-and-pipeline.md`.

Alternative approach considered: B (multi-run session pointer), rejected because six other consumers read it by session id and act on the current run.
