# Iterate: the next release passes its checks

- **Run:** iterate-2026-12-25-release-notes-large-review
- **Type:** bug
- **Complexity:** small
- **Status:** draft
- **Requirements:** FR-01.09 (release notes and changelog), FR-01.17 (independent re-check on the code host).

## Problem
Releasing 0.39.0: (1) a doc note folded into a rule kept a parenthesised date, which the agent-docs test forbids;
(2) `PR Review` could not run, because GitHub serves no diff for a PR of more than 300 files.

## Change
1. A rule line written from a note carries no parenthesised date: a run id stays as `[-> iterate-...]`, a bare date is
   dropped, other text goes into square brackets; a dated link keeps its target as inline code.
2. When `gh pr diff` refuses for the file count, the reviewer fetches the merge base and head into the base checkout and
   computes the diff with git, with external diff and textconv drivers off. The PR is never checked out. Any other
   failure still stops the review.

## Acceptance Criteria
- [ ] No rule line written from a note has a date the agent-docs test would reject.
- [ ] A PR above 300 files gets a diff and therefore a review; other diff failures stay failures.

## Limits
A release diff can still exceed the reviewer's size cap, which fails closed as before. The fix to the reviewer takes
effect only after merge, because the workflow runs the base branch's code.

## Test Completeness Ledger
| Behaviour | Test | State |
|---|---|---|
| A rule line carries no parenthesised date | `shared/tests/test_doc_inbox_undated.py` | tested |
| Over 300 files the diff is computed with git | `plugins/shipwright-security/tests/test_pr_review_large_diff.py` | tested |
| Other diff failures stop the review | `plugins/shipwright-security/tests/test_pr_review_large_diff.py` | tested |

## Verification
- **Surface:** cli (the real fallback against the closed release PR #1358).
