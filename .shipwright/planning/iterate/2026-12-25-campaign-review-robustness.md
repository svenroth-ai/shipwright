# Iterate: campaign reviews survive an ignored unit spec and a replaced pass

- **Run ID:** iterate-2026-12-25-campaign-review-robustness
- **Type:** bug (GitHub issue 1345, items 1 and 2) · **Complexity:** small
- **Affected FR:** FR-01.29

## Problem
1. The managed `.gitignore` block ignores the campaign folder, but the review pin needs the unit spec as a
   committed file of the unit branch. Every campaign project with that block loses spec, code and doubt review.
2. A pass re-recorded after a fix (`--force`) drops the earlier reply from the record, so
   `review_attested.py --check-candidates` calls it unrecorded for ever.

## Change
1. `bind_campaign_review_spec.py` copies a spec held by another worktree of the same repository to the same
   relative path in the unit worktree; the runner commits it with `git add -f`, also when it delegates.
2. The replaced pass keeps its exact reply in the history row (`pass_reply`).
3. `discard_review_candidate.py`: a person, in a terminal, outside a campaign runner, may set aside a reply that
   carries no readable verdict. An approval that names no commit, or another one, cannot be recorded and so
   counts as none; anything that reads as a rejection is never discardable. Reply, digest and reason stay in `reviews.json`.

## Verification
- Surface: cli. Tests: `shared/tests/test_campaign_review_recovery.py`.

## Limits
- The copied spec becomes part of the unit's pull request, so it is as public as the repository. Operator decision, 25 December 2026: unit specs are committed; a spec written
  before this change is checked for sensitive detail before its first bind.
- The terminal check stops an agent's ordinary tool call; it is not a security boundary.
