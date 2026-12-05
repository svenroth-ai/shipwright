# Mini-plan: U2b-4 hook reads stdin as UTF-8

1. `plugins/shipwright-iterate/scripts/hooks/intent_confirmation_hook.py`: new `read_payload(stream)` reads bytes from `sys.stdin.buffer`, decodes strictly as UTF-8, parses JSON; on `UnicodeDecodeError` prints one stderr note and re-raises; `main()` keeps its fail-open `except Exception` (exit 0, no record, no stdout).
2. `shared/tests/test_intent_hook_utf8.py`: subprocess tests with `PYTHONIOENCODING=cp1252` and `PYTHONUTF8` unset: (a) German payload with umlauts and the middle dot is verified; (b) control: the same payload decoded as cp1252 is not verified; (c) non-UTF-8 bytes record nothing, exit 0, stderr note.
3. Spec: FR-01.11 AC98 (UTF-8 under a foreign console is verified) and AC99 (invalid bytes record nothing).
4. `docs/hooks-and-pipeline.md`: one sentence in the PostToolUse row that the payload is read as UTF-8.
5. Report (not change) the other shipwright-iterate hooks that use `json.load(sys.stdin)`.
Alternatives considered: `sys.stdin.reconfigure(encoding="utf-8")` (same effect, mutates global stream state); `PYTHONUTF8=1` in hooks.json command (does not cover other launch routes).
