# Evidenced review rounds preserve the rejection history

## Scope

Bug fix restoring FR-01.11/AC11 and FR-01.11/AC13. The recorder accepted a completed internal review without a verdict, discarded evidence on rejected rows, and made every result after a rejection a forced correction.

## Acceptance checks

1. An evidenced Stage-1 or Stage-2 rejection followed by a new evidenced rejection or pass on a later descendant commit needs no forced correction. Each superseded round stays readable in order; the current review remains one object.
2. A completed internal result requires the matching reviewer reply and a pass verdict. A rejection cannot be passed on the same commit or hidden by another review. A pass cannot be replaced through the normal recording path.
3. Existing review histories remain readable. Force is still an explicit correction; the recording tool does not impose the pipeline's retry limits.

## Mini-plan

Keep a flat history inside the current row and check evidence, ancestry and immutability under the existing record lock. Check active results at F11 and update recording instructions. A list of active rows was rejected because it breaks every reader of the current row; retaining only canonical raw reply files loses findings when those files are reused.

## Architecture Review

Both reviewers approved retaining the current row and adding a flat history. The plan review asked for explicit handling of older records, ancestry, and immutable passes. `superseded` is additive and older rows without it stay readable. An unrelated commit is not a successor. A current pass blocks every ordinary replacement, including one on a descendant. For a rejected row, a new reply must name the reviewed commit. F11 tests cover reading a successor pass with the prior rejection still recorded.

## Internal Architecture Review

Ran: yes. The reviewer confirmed that the existing locked record is the smallest compatible approach. It requires a real successor verified against the reviewer's reply, rather than a later timestamp.

## Internal Plan Review

Ran: yes. The reviewer asked to separate archival readability from current F11 acceptance, test two rejections followed by a pass, and keep the explicit correction path intact. The older record schema remains readable; the current delivery checks require current evidence.

## Confidence Calibration

- **Boundaries touched:** recorder CLI, its structured reviewer payloads, on-disk review record, Git ancestry and F11 review validation.
- **Empirical probes:** real CLI round trips with distinct commits, including rejected, unrelated and missing commit candidates; then F11 reads the same record.
- **Test Completeness Ledger:** `shared/tests/test_review_round_history.py` exercises permitted new rounds, retained rejections, missing evidence or verdict, ancestral ordering and immutable passes.
- **Confidence-pattern check:** exercise the producer and consumer of the recorded JSON, not only an in-memory return value. Existing consumer tests continue to exercise single-object access.

## Doubt Review Dispositions

- **High (spec-only fix before F5c registration): fixed.** `subject_changes` counts `<run_id>/plan.md`; regression test `test_a_fix_in_the_runs_own_plan_before_registration_is_a_new_subject`.
- **Medium (stale campaign skill text): fixed** in `campaign-step-3-7-internal-reviews.md`. Promoting a delegated placeholder to a PASS keeps `--force` by design; the goal does not cover it.
- **Low (git work under the 10 s record lock): rebutted.** A timeout fails closed and is retried; moving the checks out of the lock would reopen a race between check and write.

## Carry-over

The plan, architecture and external plan reviews ran in the earlier run `iterate-2026-12-11-review-round-history` on this same plan and are carried over unchanged. That run's branch carried a local machine path in its history, so the code was re-based into one clean commit and re-reviewed here: spec round 1 rejected, round 2 passed, then code and doubt.

## External Code Review Dispositions

GLM and Codex (GPT) reviewed the sanitized product diff; both answered "revise".

- **Fixed:** F11 again skips the committed-record requirement when the project git-ignores `reviews.json` (both reviewers). An untracked but not ignored record, or one in the commit but removed from the index, is still checked; forgetting to stage it must not pass. A legacy rejection without a commit pin stays readable in `superseded` and takes no part in ancestry checks (GPT, high).
- **Not changed, judgement call:** a PASS on a later commit whose reviewed content is identical to the rejected content stays refused (GPT, high). The goal names a PASS on the rejected commit as false; an empty or bookkeeping-only successor is the cheap way to launder one, and a PASS that differs in content is the evidenced round.
- **Not a defect:** the round-history tests are missing from the diff (GLM, high). The review diff excluded `shared/tests`; the tests are in the commit.
- **Left as is, low or campaign edge:** receipts after a squash, `saved=1` re-entry, marker write on a no-op replay, symlink guard on the published reply, and the union of per-round fix paths. Each is a narrow campaign or retry edge outside the goal's single question; none lets a false result through.
