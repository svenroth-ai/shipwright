# Mini-plan: audit-hook-texts-mechanics

1. Hook texts: capture_session_id.py (F3), check_file_size.py (F4), suggest_iterate.py (F6: delete
   PHASE_PATTERNS, SKILL_NAMES, matches_phase, detect_phase_intent and the phase branches; completed and
   post-test pipelines go straight to the iterate classifier; the in-progress mismatch warning goes with the
   keyword routing), session_start_phase_quality.py (F7).
2. F5: remove the checkpoint prose from the build skill, the PostToolUse registration, reset_tool_counter.py,
   the orchestrator's reset, the `toolcall` source of estimate_context_pressure.py; stub track_tool_calls.py.
3. F10: reason code, closure verifier, stop guard hint, timing backstop, skill/reference/runner prose,
   constitution line and register note, session plan skip rule.
4. M1: `effort: medium` in the five reviewer definitions.
5. Tests first for each; docs/hooks-and-pipeline.md and docs/guide.md in the same diff; spec ACs.

## Alternative considered
Only reword (router text, checkpoint threshold, "self-review optional"). Rejected: the operator decided on
removal, and the measured numbers (router 760 compliance suggestions, 0 followed; counter at 1153 against a
threshold of 120) show rewording would keep the cost.
