# Mini-plan
1. `confirm_unit_complexity.py`: a person writes `Complexity confirmed: <level> - <reason> (date)` into the unit spec header; `classify_complexity.py` then uses it instead of the keyword/history estimate. Declared level and risk floors still apply.
2. `mark_unit_merged_by_operator.py`: verify the PR is MERGED, run the existing audited `loop_claim.py mark`, note whether the merged diff's reviews.json shows spec and code completed, clear the campaign blocker, fast-forward the campaign worktree.
3. Shared terminal prompt (`lib/operator_terminal.py`), reused by the existing discard command.
4. TMPDIR refusal message names the way out.
