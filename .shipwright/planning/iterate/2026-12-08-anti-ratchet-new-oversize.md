# Iterate Spec: anti-ratchet refuses a newly oversize file

- **Run ID:** iterate-2026-12-08-anti-ratchet-new-oversize
- **Type:** change
- **Complexity:** medium (floor from `cross_component`: a hook script changes)
- **Status:** draft

## Goal
The commit hook and the required CI check `Anti-ratchet + allowlist diff` refuse a file that this change newly
pushes over its size limit without a baseline entry. Today only growth of an existing entry is refused; 13 files
over 300 lines reached main unlisted (compliance finding H1).

## Acceptance Criteria
- [ ] `anti_ratchet_check.py --staged` exits 1 and names the file when a staged file is over its limit, has no
      baseline entry, and was new or at or under the limit at `HEAD`.
- [ ] `anti_ratchet_check.py --worktree --base <sha>` does the same against the merge-base of `<sha>` and `HEAD`.
- [ ] A file that was already over the limit and unlisted before the change is not refused, edited or renamed.
- [ ] A file listed before the change whose entry does not follow it (rename, or entry dropped, with or without
      an edit of the file) is refused while it is still over the limit.
- [ ] A merge commit is not refused for a file that one parent already carried over the limit and unlisted.
- [ ] With a baseline present, a `--base` that cannot be resolved exits 1; so does a git failure with
      `--require-baseline` or `--base`.
- [ ] `bloat-check.yml` passes the base of the pull request (or the previous tip of main on push).
- [ ] No second checker: the entry point stays `anti_ratchet_check.py`; limits and skip rules come from
      `lib/bloat_baseline.py`.

**Pre-build AC record (Step 2a):** FR-01.17, new criterion (text in `ac-record.jsonl`).

## Spec Impact
- **Classification:** modify
- **ADD:** none
- **MODIFY:** FR-01.17 (one new acceptance criterion)
- **REMOVE:** none

## Out of Scope
- Blocking files that are already over the limit (no retroactive block).
- Scaffolding the gate into adopted projects (ADR-198 stays).
- The vendored copy of the checker in shipwright-webui.
- The Stop hook and the Group H audit.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `anti_ratchet_check.py --json` (new key `unlisted`) | `hooks/build_bloat_diff.py` (PR comment) | JSON |

## Confidence Calibration
- **Boundaries touched:** the `--json` document of the checker.
- **Empirical probes run:**
  - Replay of the real case: on the tree before the split commit of finding H1, the rule refuses exactly the 13
    files the audit named.
  - This repository, this branch: exit 0 staged and against `origin/main`, about 3 s; 150 commits back about 4 s.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | 1 | A file newly over its limit is refused when staged (new file, crossing file, prompt file) | tested | tests/test_anti_ratchet_check_new_files.py::test_staged_refuses_a_file_newly_over_its_limit PASSED |
  | 2 | At or under the limit, unlimited file types and fixtures pass | tested | tests/test_anti_ratchet_check_new_files.py::test_staged_allows_what_no_limit_forbids PASSED |
  | 3 | Unlisted old debt may be edited and renamed | tested | tests/test_anti_ratchet_check_new_history.py::test_unlisted_debt_may_be_edited_and_renamed PASSED |
  | 4 | A listed file renamed or de-listed without its entry is refused | tested | tests/test_anti_ratchet_check_new_history.py::test_a_listed_file_renamed_without_its_entry_is_refused PASSED |
  | 5 | Dropping an entry alone is refused, also at CI | tested | tests/test_anti_ratchet_check_new_history.py::test_dropping_an_entry_alone_is_refused_so_debt_cannot_be_laundered PASSED |
  | 6 | Merges (two parents and octopus) do not refuse a parent's debt | tested | tests/test_anti_ratchet_check_new_history.py::test_every_parent_of_an_octopus_merge_counts PASSED |
  | 7 | --worktree --base judges only this branch; unresolvable base fails | tested | tests/test_anti_ratchet_check_new_history.py::test_an_unresolvable_base_fails_closed PASSED |
  | 8 | A broken parent baseline does not block its repair | tested | tests/test_anti_ratchet_check_new_history.py::test_the_commit_that_repairs_a_broken_baseline_is_not_blocked_by_it PASSED |
  | 9 | A real git commit is refused by the real pre-commit script | tested | tests/test_anti_ratchet_check_new_history.py::test_a_real_git_commit_is_refused_by_the_installed_hook PASSED |
  | 10 | The checker's JSON reaches the PR comment (round trip) | tested | tests/test_anti_ratchet_check_new_history.py::test_the_pr_comment_names_a_refused_file_and_is_not_green PASSED |
  | 11 | The workflow passes the event's base to the checker on GitHub | untestable | requires-external-nondeterministic-service (runs on this PR itself) |

- **Confidence-pattern check:** the first implementation passed its tests and the reviews still found the
  entry-drop path, octopus merges and the push base; each got a test or a rule. Breadth: 0 untested-testable.
  Integration: the real hook, real merges and the JSON-to-comment round trip run against real git.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run pytest shared/tests/test_anti_ratchet_check_new_files.py -q`
- **Evidence path:** `.shipwright/runs/iterate-2026-12-08-anti-ratchet-new-oversize/`

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** sound and well scoped; main gap was a path that launders debt by dropping an entry first.
- **Findings:**
  - security/medium, fix: dropped entries are candidates even when the file did not change.
  - completeness/medium, fix: parent baseline reading specified; decline the "malformed = exit 1" half, it would
    block the commit that repairs a broken baseline.
  - completeness/medium, fix: push and manual runs without a base; one concurrency group per push to main.
  - completeness/medium, fix: unborn HEAD is "no parent".
  - completeness/low, fix: old path's limit, copies are additions; similarity heuristic disclosed.
  - completeness/low, disclose: untracked files in `--worktree --base`.
  - architecture/low, fix: JSON status and the PR comment's green condition.
  - completeness/low, fix: glossary, workflow header, docstrings.
  - performance/low, fix: batched blob reads.
- **Known limitations:** similarity-based rename detection; `--worktree --base` ignores untracked files.
- **Status:** 7 fixed, 1 disclosed (one half-finding declined with reason)

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** low
- **Summary:** build it, option A is the smallest version that does the job.
- **Findings:**
  - necessity/low and smallest-option/low: confirm option A, nothing to change.
  - security/low, fix (already present): the PR comment's allowlist diff names newly added entries.
  - completeness/medium, fix: behaviour for all-zero base, rewritten history, unborn HEAD specified; CI already
    checks out full history.
  - completeness/low, decline the suggested direction: the "before" side is judged with the OLD path's limit,
    so a rename into a stricter class counts as newly over; test added.
- **Known limitations:** none
- **Status:** 2 fixed, 1 declined

## External Plan Review
- **Verdicts:** glm=approve, openai=revise
- openai/high "deleting the baseline bypasses the dropped-entry check": rejected. The hook and CI of this
  repository pass `--require-baseline`, which already fails a commit without a baseline (covered by
  `test_a_staged_deletion_with_the_file_still_on_disk_blocks`). A project without that flag that removes its
  whole baseline removes the whole gate, the growth rule included; that behaviour predates this change.
- openai/medium per-parent rename resolution: already so (one change map per parent); merge test present.
- openai/medium push with an unresolvable previous tip passes: fixed, it now fails.
- openai/low PR comment on `status: error`: already handled by the comment builder.
- glm/medium line-count semantics: same newline count as the baseline scan; stated.
- glm/low octopus merge: fixed.
- glm/medium per-parent diff, push all-zero base: fixed as above.
- glm/low note for `--worktree` without `--base`: fixed.

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-08-anti-ratchet-new-oversize/architecture_brief.md`
- **Verdicts:** glm=approve, openai=approve
- **Smallest thing that would do (per reviewers):** as proposed (option A)
- **Findings:** two low confirmations, nothing to change
- **Reconciliation:** the mini-plan had rejected the whole-tree block; both reviewers reject it too.

## Self-Review
1 Spec compliance: pass. 2 Error handling: pass (git failures raise one error type, handled in the CLI).
3 Security: pass (no shell; a base starting with "-" is refused). 4 Test quality: pass. 5 Performance: pass
(batched blob reads). 6 Naming and structure: pass (all new files under 300 lines). 7 Boundaries: pass (round
trip test). 8 Test hygiene: pass.

## External Code Review Findings
- openai/high line feed in a file name splits the batch input: accepted-and-fixed, test added.
- openai/medium unresolvable `--base` without a baseline exits 0: rejected. Without a baseline and without
  `--require-baseline` there is no gate at all; CI passes the flag. Spec wording made precise.
- openai/medium the divergent-history test did not tell merge-base from tip: accepted-and-fixed.
- glm/medium `--worktree --base` ignores intermediate merges: rejected. Debt a branch brings in from anywhere
  but the base is new to the base through this change, so refusing it is the rule; merged base commits are
  behind the merge-base.
- glm/low stale PR base sha: accepted as is (errs on the strict side).
- glm/low copy status mapping: rejected, copies are judged as additions and `-C` is not passed.
- glm/low unmerged index path reads as missing: rejected, git refuses a commit with unmerged paths.

## Code Review Findings
- medium stale architecture-rule notes in the stack profile: accepted-and-fixed, block re-rendered.
- low missing git-failure test, low set name, low glossary sentence order: accepted-and-fixed.

## Doubt Review Responses
- high, pinned workflow text in an untouched test: fixed, the pin now covers the base argument too.
- medium, `build/` also matched `shipwright-build/`: fixed (skip directories are whole path components). Three
  over-long files this hid are listed as grandfathered: `cache_repair_lock.py` 457, `test_hooks.py` 408,
  `test_reviewer_orchestration.py` 303. They are old debt, not new crossings.
- medium, a revert that re-adds a deleted over-long file is refused: kept and documented in the guide. No
  unlisted over-limit file is on main today, and the remedy (an entry) is one line.
- low, unreachable previous tip on push: moot, the ruleset forbids non-fast-forward pushes to main.
- low, amend after a hook-less commit: documented, CI compares with the pull request base.

