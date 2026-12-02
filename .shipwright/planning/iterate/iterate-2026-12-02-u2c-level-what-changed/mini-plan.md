# Mini-plan U2c: change level and "what changed for you"

Goal: code decides the LEVEL of a change from the diff (none / FR-AC / CAP-SCN / intent), names the intent.md elements that need a question, and F12 prints a plain 1-3 line block from the spec-impact record. F11 refuses a confirmed-element rewording or removal that has no record of this branch.

1. `lib/intent_change_level.py` (pure classify over parsed docs; git reads for the old intent and the changed paths).
2. `lib/intent_what_changed.py` (pure block builder + FR index loader reading titles only, never AC text).
3. `tools/intent_change_report.py level|block`: CLI next to the question builder; `level` output feeds `intent_confirm_question.py --diff`.
4. F11: `evaluate_change` in `intent_confirmation_rule.py` (confirmed at merge-base, now reworded-and-demoted or removed, no verified record of this branch naming it) wired into `intent_confirmation_check.py`; inherited follow-ups: name the gitignored-records case, treat a git read failure (None) as cannot-verify rather than "not in the commit".
5. Prompts: `references/change-level.md`, one line each in path-a/path-b, an unconditional block row in F12.md; docs/hooks-and-pipeline.md.
6. No intent.md: every path says "not applicable"; proven on fixtures. Shipwright has no intent.md yet.
7. Tests: one in-process file (20 cases, ~1 s), git faked, no subprocess.
Alternative approach considered: classify by AI judgement - rejected because the brief fixes the level as decided by code.
