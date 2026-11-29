# Mini-plan U2a1: confirmation record

Goal: a `confirmed` element in intent.md is backed by a hook-written, chained, verified record; F11 reds anything else.

1. lib/intent_confirmation.py (hash, digest, preview verification, record building, locked append, dedupe by tool_use_id) and lib/intent_confirmation_rule.py (F11 rule: chain, writer, latest-per-element, hash, multi-select, digest-only fallback, P0).
2. plugins/shipwright-iterate/scripts/hooks/intent_confirmation_hook.py: PreToolUse dwell stamp + guard on the drop folder; PostToolUse record writer; registered in shipwright-iterate hooks.json only.
3. verifiers/intent_confirmation_check.py registered in CLAIM_CHECKS; applies only when the branch changes intent.md or a record.
4. .gitignore + template re-include the drop folder; register entry never-intent-self-confirm -> hook; hooks-and-pipeline.md rows.
5. Tests: one in-process file (24 cases), no subprocess, no new suite.
Risk: a payload without previews -> digest-only fallback (weaker, named). Codex: unavailable.
