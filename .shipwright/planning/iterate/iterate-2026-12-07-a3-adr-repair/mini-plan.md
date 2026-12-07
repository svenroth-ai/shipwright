# Mini-plan: ADR repair (agent-docs A3)

1. Tests first: the repair tool on a small log (fence, duplicate, pair, refusals, repeatability, line endings) and
   three checks on this repository's log (no identical bodies, duplicates point at originals, F2/F3).
2. `scripts/repair_decision_log.py`: dry run by default; `--apply` writes the log once under the decision-log lock and
   refreshes both indexes. Reuses the entry reader and `mark_superseded`.
3. A plan file records every change with its evidence. A pair is marked only when the later entry replaces the whole
   earlier decision; partial or doubtful pairs go to a list for the pull request.
4. Apply the plan, run the audit checks before and after, update the two docs that list writers and maintainer tools.

Work breakdown: tool and tests; sweep and plan; apply; docs.

Alternative approach: edit the log by hand. Rejected: not repeatable after a merge from main, and a hand edit of a
1.3 MB file with CRLF line endings cannot be reviewed line by line with confidence.

Risks: marking a decision that still holds (mitigated: whole-replacement rule and the unsure list); a release appending
entries before the merge (the tool can be run again).
