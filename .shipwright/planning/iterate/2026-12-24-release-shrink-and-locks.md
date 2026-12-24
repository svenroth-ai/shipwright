# Iterate: a release passes a legitimate shrink and its own lock files

- **Run ID:** iterate-2026-12-24-release-shrink-and-locks
- **Type:** bug
- **Complexity:** medium
- **Status:** implemented
- **Requirement:** FR-01.09
- **Issues:** #1346, #1351

## Problem
1. `release.py sync` stops with `content_floor` when the committed `change-history.md` was written by an
   older generator. The refresh tool has `--allow-shrink`, the release CLI has no way to pass it.
2. The release stops on `CHANGELOG.md.lock` and `shipwright_events.jsonl.lock`, sidecars its own steps create.
   Four checks see them: the pre-commit tree check, the candidate audit, the post-commit release audit and the
   close-phase clean-tree check.

## Acceptance criteria
- [x] `release.py sync --allow-shrink <document>` waives the floor for the named documents only; without it nothing changes.
- [x] A refused `sync` leaves a tree the approved rerun can release: manifests put back, its event file kept.
- [x] A refused refresh names the documents and why; a waived one names the documents it covered.
- [x] The skill asks the operator before using the switch and never adds it on its own.
- [x] An empty, untracked lock file of the two names does not stop any of the four checks.
- [x] A lock file with content, a tracked one, another name or another folder still stops them.

## Out of scope
Changing the floor ratio, the lock helper, or the gitignore template.

## Affected boundaries
`git status --porcelain` output (both separators), the release CLI arguments, the refresh tool's JSON.

## Verification (medium+)
- **Surface:** cli

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** high
- **Summary:** lock-file half sound; the shrink half failed on the leftovers of the refused first attempt.
- **Findings:** staged manifests block the rerun (high, fixed: restored on refusal) · event file of the refused run lost (high, fixed:
  kept in run state) · audit refusals do not change the exit code (medium, fixed: tests assert the refusal itself) · work-tree
  prefix and quoting at all sites (medium, fixed in one helper) · blanket waiver (medium, fixed: per-document switch) ·
  unattended source undefined (medium, fixed: no automatic answer) · helper loaded two ways (low, fixed: standard library only) ·
  no fifth check found (low, no action).
- **Known limitations:** none
- **Status:** 7 fixed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** build option A; tie the operator's approval to the named documents and define an uninspectable lock file.
- **Findings:** option A smallest (low, no action) · blanket waiver (medium, fixed) · names must follow the lock helper (low,
  fixed: test creates the locks with the real helper) · uninspectable lock (low, fixed: stays a finding, never staged).
- **Known limitations:** none
- **Status:** 3 fixed

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-24-release-shrink-and-locks/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed, with one shared predicate.
- **Findings:** deleting the locks instead costs more standing rules (accepted, not taken).
- **Reconciliation:** nothing to reconcile.

External plan review: glm=approve, openai=revise. Accepted and fixed: refusal output names documents and reasons, rename records
keep both names, the helper finds the work-tree prefix itself, negative lock cases tested.

## Confidence Calibration
- **Boundaries touched:** `git status --porcelain` (-z and lines), release CLI arguments, refresh tool JSON and arguments.
- **Empirical probes:** real git with real lock helper, including a project in a subfolder with a space; refused and approved
  sync on real git with the real manifest sync through commit-and-tag.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence |
  |---|---|---|---|
  | 1 | candidate audit ignores the real lock sidecars, also in a subfolder | tested | test_the_locks_the_lock_helper_leaves_do_not_refuse_the_candidate_audit |
  | 2 | other lock states still refuse | tested | test_anything_else_still_refuses |
  | 3 | rename second name kept | tested | test_the_second_name_of_a_rename_is_never_read_as_a_lock_record |
  | 4 | release audit scope not refused by the locks | tested | test_release_scope_is_not_refused_by_the_releases_own_lock_sidecars |
  | 5 | commit ignores empty locks, stops on content, never stages them | tested | test_the_releases_own_empty_lock_sidecars_do_not_stop_the_commit |
  | 6 | close-phase clean-tree check | tested | test_the_releases_own_lock_sidecars_do_not_fail_the_clean_tree_check |
  | 7 | refused sync then approved rerun releases | tested | test_a_refused_shrink_leaves_a_tree_the_approved_rerun_can_release |
  | 8 | only named documents forwarded | tested | test_the_override_reaches_the_refresh_only_for_the_named_documents |
  | 9 | floor waived per document | tested | test_only_the_named_document_is_let_through |
  | 10 | emptied document never waived | tested | test_an_emptied_document_is_never_let_through |
  | 11 | a manifest edited during the refresh is left alone and named | tested | test_a_manifest_edited_during_the_refresh_is_left_alone_and_named |
  | 12 | a take-over keeps the refused sync's event file | tested | test_a_take_over_keeps_the_event_file_of_the_refused_sync |
  | 13 | a waived run reports the documents and reasons | tested | test_the_entry_point_waives_the_named_document_and_says_by_how_much |
  | 14 | a name that is no evidence document is rejected | tested | test_a_name_that_is_no_evidence_document_is_rejected |
  | 15 | locks are dropped even when the user hides untracked files | tested | test_a_user_who_hides_untracked_files_is_still_not_blocked_by_the_locks |
  | 16 | integration: approved shrink released through the replayed release (AC17) | tested | test_ac17_a_far_smaller_evidence_document_the_operator_approved_is_released_and_named |
  | 17 | integration: the release's own locks do not stop it (AC18) | tested | test_ac18_the_releases_own_empty_lock_files_do_not_stop_it |

## Verification (medium+)
- **Surface:** cli
