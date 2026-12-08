# Iterate Spec: compliance-release-hygiene

- **Run ID:** iterate-2026-12-07-compliance-release-hygiene
- **Type:** change
- **Complexity:** medium
- **Status:** implemented
- **Source:** triage card trg-69f76692 (absorbs trg-b473c76a, trg-f68e214e)

## Goal
Close five small gaps in the compliance and release area: evidence a release must not commit, a lock file iterate
commits, a requirement report that hides a recorded failure, work events that do not say whether the test run was
full or diff-selected, and a skill description over the hard length limit.

## Acceptance Criteria
- [x] A refresh of the evidence documents (release path and documents-only PR path) whose regenerated change history
  says the commit history could not be read is refused: non-zero exit, nothing delivered, documents rewound.
  `--allow-shrink` does not waive it.
- [x] The canonical ignore list (template and the repository's own `.gitignore` block) ignores the review record's
  lock file under `planning/iterate/`; the one lock file already tracked in this repository is removed from git.
- [x] A requirement whose latest test run recorded a failure (explicit skip count, `total - passed - skipped > 0`)
  has a status naming the number of failed tests in the traceability matrix and in the test evidence; both documents
  carry a short legend of the status words.
- [x] The completed-change event written at finalization records `tests.scope` = `full` or `diff`, read from the F0
  runner's own retained run manifest, never typed by an agent; absent when no manifest exists (finalization says so
  on stderr). `full` only when the newest manifest of that run has no skipped unit, no resume and no gated marker.
  An amendment cannot set it and does not lose it.
- [x] A run marked `diff` is never listed or counted as a full-suite run, and the reports mark its pass count as a
  diff-selected run. Events without the marker are judged as before.
- [x] `check_skill_authoring.py --all` reports no hard finding for the compliance skill; the trigger and
  do-not-trigger words are all kept.

## Spec Impact
- **Classification:** modify
- **ADD:** none (no new FR)
- **MODIFY:** FR-01.10 (new criteria for the refused refresh and the failing status; the full-suite criterion changes),
  FR-01.11 (new criteria for the ignored lock file and the run-scope marker)
- **REMOVE:** none

## Out of Scope
- Backfilling the marker onto past events.
- Removing already committed lock files in consumer projects (an ignore rule does not untrack).
- The `_No commits found in git history._` wording (a repository with no recorded work).
- Any change to how F0 selects units.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `suite_retention.Retention.publish` (manifest.json) | new `f0_run_scope` reader at finalization | JSON |
| `iterate_tests_block.derive_tests_block` (`tests.scope`) | compliance `WorkEvent.from_dict`, `_latest_suite`, RTM and test evidence | JSONL event |
| compliance `change_history.generate` (marker line) | `compliance_refresh_produce.produce` | Markdown |
| `shipwright-gitignore.template` | `gitignore_canon` self-heal in consumer projects | gitignore |

## Confidence Calibration
- **Boundaries touched:** see above
- **Empirical probes run:** a fresh `finalize_iterate.py` process stamping `tests.scope` from a published F0 record ·
  the release entry point `refresh_compliance_docs.main --stage --allow-shrink` on an unreadable history ·
  `git check-ignore` against the canonical rules · regenerated iterate golden trace (one line removed, the lock file)
- **Test Completeness Ledger:** all behaviors tested, none untested
  - unreadable history refused and rewound, both documents, with and without --allow-shrink: `shared/tests/test_refresh_history_unavailable.py`
  - generators write exactly the refused lines: `plugins/shipwright-compliance/tests/test_report_failing_and_run_scope.py`
  - failing status, count in the verdict line, shared legend, no false failure without a skip count: same file
  - diff run marked, never a full suite, does not raise the bar, "no full run" wording: same file
  - scope from the F0 record (full, skipped, resumed, gated, newest attempt, unclear record), typed value overwritten,
    amendment refused and preserved, fresh-process finalize: `shared/tests/test_f0_run_scope.py`
  - lock file ignored, record file kept: `shared/tests/test_reviews_lock_ignored.py`
  - skill description within the limit: `check_skill_authoring.py --all`
- **Confidence-pattern check:** no claim rests on a return value alone; the event log, the restored files and the git
  index are read back

## Verification (medium+)
- **Surface:** cli
- **Runner command:** pytest of the new tests through the real producers (see mini-plan "Test strategy")
- **Evidence path:** `.shipwright/runs/iterate-2026-12-07-compliance-release-hygiene/`

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Focused plan, but the marker could be wrong for resumed and gated runs; two follow-on files missing.
- **Findings:** reuse the stage_f0_evidence lookup (medium, fix) · resumed/gated runs would read full (high, fix) ·
  scn01 golden records the lock file (medium, fix) · refusal status missing from the changelog reference (medium, fix) ·
  whole-line match, before the content floor (low, fix) · amendment could type `scope` (low, fix) ·
  pruned manifests go unreported (low, fix: stderr line) · threshold maximum and legacy output unspecified (low, fix)
- **Known limitations:** five retained manifests are shared by all sessions, so the marker can be absent (never wrong).
- **Status:** 8 fixed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Justified; option A, reusing the existing manifest helpers and treating resumed/gated runs as `diff`.
- **Findings:** take option A (low, fix) · no second manifest parser (medium, fix) · three not-full signals (medium, fix) ·
  report a missing marker (low, fix) · refuse on a producer value instead of Markdown text (medium, decline: the producer
  is a subprocess whose only output is the documents; one shared constant matched as a whole line cannot drift) ·
  the dashboard's AI-share line must be covered too (part of the same finding, fix) · refusal names the fix (low, fix) ·
  keep the rule beside the helpers (low, fix)
- **Known limitations:** none beyond the above.
- **Status:** 7 fixed, 0 disclosed, 1 declined

## External Plan Review
- **Verdicts:** glm=approve · openai=revise
- **Findings:** newest of several attempts of one run must win (openai, accepted, tested) · refusal must be driven through
  the delivery entry point (openai, accepted, tested on `--stage`; `--pr` shares the same refusal branch) · amendment path
  must be tested through `record_event` (openai, accepted, tested) · malformed or older manifest (glm, accepted: malformed
  -> no marker, no selection block -> judged by unit outcomes) · real tracked lock path in the ignore test (glm, accepted) ·
  marker collision with repository text (glm, rejected: whole-line match in two generated documents, neither of which
  lists commit messages) · re-finalization after pruning (glm, rejected: an event is appended once, not re-stamped) ·
  `progression_result` with zero totals (glm, rejected: returns before the new helper; existing tests cover it)

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-07-compliance-release-hygiene/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed (option A)
- **Findings:** keep the ignore rule and untrack in the same change (accepted) · a future skip reason must not read as
  full (accepted: `full` only when every unit outcome is a pass and none of the not-full signals is present; anything
  else without such a signal gets no marker)
- **Reconciliation:** the plan had rejected an agent-typed value; the reviewers rejected it too.


## Code Review Dispositions
- **code-reviewer:** high (the report reader and the FR-history reader lost `tests.scope` on an amendment) fixed in both
  copies, pinned by the parity test and through `collect_events` · docstring fixed · manifest read through
  `load_and_validate_manifest` · documents pinned against `COMPLIANCE_MDS` · refusal test checks the log ·
  `getattr` in `_latest_suite` kept (the grade engine passes its own event objects).
- **External code review:** glm=revise, openai=revise. Fixed: an open finding or stale proof hid the failure count.
  Declined: "only diff-selected runs" can be false (unreachable: any unmarked tested event is a full-suite candidate) ·
  lock file not untracked (it is, the review diff left `.shipwright/` out) · scope without a `tests` block (there are no
  counts to describe) · `tests: null` amendment loses the marker (it removes the counts the marker describes) ·
  trigger words (all kept; `check_skill_authoring.py` passes) · two test-style notes.
- **doubt-reviewer:** (high) a read error on the shared F0 records could cost the whole event: fixed, tested. (low) the
  verdict line missed combined statuses: fixed, tested. Answered without change: *marker beside typed counts* - it
  describes the F0 run; readers act on `diff` only and `full` never promotes a run. *Test root added after F0* - F5a
  staging refuses a retained run whose unit set differs, so such a run is not delivered. *No way out of the refusal* -
  the card asks for fail closed and no CI job runs the refresh; the message now names the 30 s limit and the shallow
  clone. *Marker kept across an amendment* - an amendment corrects the bookkeeping of the same run.

