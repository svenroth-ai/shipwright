# Mini-plan G1: merge readiness verdict and a thin close (medium)

Goal: one tool answers `merge | review_red_only | stop` for a campaign PR and prints the literal merge command (it never merges); `close` wraps the two existing writers.

Work:
1. `plugins/shipwright-iterate/scripts/lib/merge_readiness.py`: pure decision over an injected `gh` (state, head, base behind, conflicts, check rollup, PR Review status description, review comment).
2. `plugins/shipwright-iterate/scripts/tools/campaign_merge.py`: `merge-readiness` (reuses `lib.review_attribution.verify`, exit 0/10/20) and `close` (refuses a PR GitHub does not report MERGED; then `loop_claim.py mark-merged` and `campaign_progress.py update-status`).
3. New reference `campaign-step-3g-merge-readiness.md`; one comment-only edit of the existing `--watch` line in `campaign-mode.md` (1708 lines stay 1708).
4. Table-driven tests with a stubbed `gh`, plus a test pinning the gate description strings to the gate's source.
5. New AC FR-01.11/AC72 (adopted spec), changelog drop, decision drop.

Decisions: the review is never judged by the tool: only the description "review blocked or did not complete" yields `review_red_only`, with the review's PR comment printed; the three machinery failures yield `stop`. Admin merge appears only as `merge_command_if_granted`.
Risk: a gate string drifting (test pins it); a red PR Review plus another red check (stop); required-vs-optional checks (all checks treated as required, conservative).

Revision after the external plan review (all folded in):
- Required checks come from GitHub's own list (`gh pr checks --required --json name,state,bucket`); an empty or unreadable set is `stop`. Non-required red/pending checks are listed, never blocking.
- Every state is mapped explicitly (green / red / pending / unknown); unknown stops.
- Review reasons are tied to the head (comment names the head's short sha, or sits between the head commit and the head's own PR Review status); none belonging to the head = `stop`.
- Routing after a failed `--watch` is spelled out in the reference file for all of exit 0, 10, 20 and 2.
- `close`: mark-merged then update-status; a failed second write exits non-zero with the exact retry command; a retry skips mark-merged when the unit is already merged at the same commit.
- Tests: malformed gh (non-JSON, missing fields, non-zero exit), the gate strings pinned by calling `decide_gate` itself, an unknown description is a tested `stop`.
