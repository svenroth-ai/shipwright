# Merge readiness for campaign PRs: a verdict tool and a thin close

Run: iterate-2026-12-03-g1-merge-readiness (campaign dfp-generator, unit G1). Spec: campaign brief rev 6, section G1; operator decision 5b (the merge tool never merges).

Campaign step 3g stopped on any red check, including a red `PR Review`, although the operator has a standing grant to admin-merge when that review check is the only blocker. New `campaign_merge.py` (iterate plugin, next to `campaign_init.py`) adds `merge-readiness` (answers `merge | review_red_only | stop`, prints the literal `gh pr merge ... --match-head-commit` line, never merges) and `close` (a thin wrapper over `loop_claim.py mark-merged` and `campaign_progress.py update-status`; it refuses a PR that is not MERGED). The decision lives in `lib/merge_readiness.py`; the 3g branch is a new reference file linked from `campaign-mode.md` on one existing line (1708 lines stay 1708).

Decisions the reader should not have to rediscover:
- The tool never judges the review. The gate has one description ("review blocked or did not complete") for a model block and for an unfinished review, so it returns `review_red_only` with the review's own comment, labelled not-a-recommendation; the three machinery failures and any unknown description are `stop`.
- Only GitHub's own required checks block; the required contexts come from the base branch rules because `gh pr checks --required` lists only checks that already reported. A required check that never ran, unreadable rules, an empty set, duplicates (worst state wins) and any unknown state are `stop`.
- The reasons printed belong to THIS head's own review run (status `target_url` run: `head_sha` equals the pinned head, comment by `github-actions` created inside the run's window). No such comment means `stop`: a review that crashed before commenting stops instead of returning `review_red_only`.
- `close` is idempotent: if `update-status` fails after `mark-merged`, it exits non-zero and prints the retry command; a retry skips `mark-merged` when the unit is already merged at the same commit.

## Architecture Review

Options: add shell to the line-capped 3g; a new tool plus reference file (chosen); do nothing and let the operator read every review-only red by hand. Verdicts: glm approve; openai (codex leg) reject; internal architecture reviewer approve.

| Reviewer | Finding | Disposition |
|---|---|---|
| openai (medium, proportionality) | the classifier depends on the gate's wording; do nothing and use the existing stop | rejected-with-reason: contradicts the normative G1 scope and operator decision 5b; the operator already chose a tool over a manual read |
| glm (low, ownership) | gate strings are duplicated knowledge; unknown strings must be an explicit stop | accepted-and-fixed: a test calls `decide_gate` itself, any unknown description is a tested `stop` |
| internal (medium) | reasons from an untrusted comment; `review_red_only` can read as permission | accepted-and-fixed: author filter, quoted-data wrapper, a notice, a separate exit code and an `--admin` line named `merge_command_if_granted` |
| internal (medium) | acceptance cases miss missing required check, gh failure, unknown description, attribution failure | accepted-and-fixed: all are tested `stop`s |

## External-Plan-Review-Findings

| Reviewer | Finding | Disposition |
|---|---|---|
| glm, openai (medium) | "every check is required" contradicts the brief | accepted-and-fixed: required contexts from GitHub, non-required reported only |
| openai (high) | reasons may be stale or from a prior head | accepted-and-fixed: tied to the head's review run |
| openai (high) | the 3g routing after a failed watch is underspecified | accepted-and-fixed: the reference lists exits 0, 10, 20 and 2 |
| openai, glm (medium) | `close` has no recovery for a partial write | accepted-and-fixed: retry command and idempotent re-run |
| glm (medium) | map pending, skipped, cancelled, neutral explicitly | accepted-and-fixed: one mapping table, unknown stops |
| glm (low) | malformed `gh` cases must not yield `merge` | accepted-and-fixed: non-JSON, missing fields, non-zero exit, timeout, missing gh |

## Internal-Plan-Review-Findings

| Reviewer | Finding | Disposition |
|---|---|---|
| opus-plan-reviewer (high) | no author filter; a short-sha shortcut skips the time check | accepted-and-fixed: bot author only, no sha shortcut |
| opus-plan-reviewer (high) | commit date is not push time, a prior head's comment can pass | accepted-and-fixed: run `head_sha` and run window |
| opus-plan-reviewer (high) | a required context that never reported is invisible | accepted-and-fixed: contexts read from the branch rules; missing is `stop` |
| opus-plan-reviewer (medium) | duplicate names keep the last; exit-code gaps; `close` does not bind PR to unit | accepted-and-fixed: worst state wins, every failure is exit 2, `close` checks the branch |
| opus-plan-reviewer (low) | no comment means stop (differs from the brief for a crashed review) | accepted: recorded above; `mergeable=UNKNOWN` retry not added (a stop is safe), `--repo` not pinned (the orchestrator runs in the repo), plugin cache sync after merge is the orchestrator's |

## Confidence Calibration

Probe of the real GitHub shapes against merged PR 1173: `gh pr checks --required --json name,state,bucket` returns those fields; the review comment carries `author.login = github-actions` and `createdAt`; the PR Review status carries `description`, `updated_at` and a run `target_url`; `rules/branches/main` lists the six required contexts. No finding; a second probe (a failing PR) found none to run against. Not probed: a live red `PR Review` (none exists to read), `mergeable=UNKNOWN` timing.
