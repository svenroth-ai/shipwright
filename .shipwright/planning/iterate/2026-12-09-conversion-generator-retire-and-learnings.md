# Iterate Spec: conversion-generator-retire-and-learnings

- **Run ID:** iterate-2026-12-09-conversion-generator-retire-and-learnings
- **Type:** change
- **Complexity:** medium
- **Status:** draft

## Goal
Add the retire step ("Streich") to the plugin-conversion generator, as defined by the operator's harness-audit handover (local `Spec/audit-2026-12-08-harness.md`, section "Handover for the conversion generator", triage card trg-d8bf7528), and build the learnings of the dfp-grade conversion into the generator so the compliance conversion starts better.

## Acceptance Criteria
- [ ] AC150: retire findings (severity `retire`, four reasons, evidence), gate-1 block, `Rt-F-nn` unit before Ts/T1, stop function allows change/remove, final report counts removed tests; campaigns without retire findings unchanged.
- [ ] AC151: final report says growth plainly, host recorded and compared like for like.
- [ ] AC152: pin search includes shared tests.
- [ ] AC153: worktree add retried once after a timeout, only half-made leftovers removed.
- [ ] AC154: closing checklist in the final report (golden lock presence stated), not an open point.
- [ ] AC155: disposition error names the cut fragment and the `;` rule.

**Pre-build AC record (Step 2a):** six `add` items, owner FR-01.11, all decided by code (`auto`, no question: no existing AC changed or removed, one owning FR); frozen in `ac-record.jsonl`.

## Spec Impact
- **Classification:** modify
- **ADD** (new FR appended): none
- **MODIFY** (existing FR changed): FR-01.11 - six acceptance criteria added (AC150 to AC155)
- **REMOVE**: none

## Out of Scope
- No panel, no new answer file and no new checker for retire (handover: keep it lean).
- No change to `campaign-mode.md` (F9) or the self-review pass (F10): they belong to the iterate conversion.
- No change to the running or finished dfp-grade campaign, its golden folder, any lock file, `approved_deltas.json`, `panel_authorization.json`.
- A closing unit inside the loop (learnings 5 and 9) is not built; the final report carries the closing checklist and the docs name it. A follow-up could make it a loop unit.
- Learnings 6 (gate-1 question) and 8 (runner prompt) are built as text plus an optional approval key; whether the auto-mode classifier accepts a recorded answer is not testable here.

## Design Notes
Retire extends the existing machinery instead of duplicating it: findings reader (`findings_disposition`), decisions file and `resolve`, gate-1 renderer, `extend` unit builder, stop function, final report, `_lost` explanation of removed tests. New ids: `Rt-F-nn` (neither wave nor lock-exempt). Version stamp: the decisions file only gains `retire` when the findings file holds retire findings, so a campaign without them (dfp-grade) behaves exactly as before; unit texts of already rendered campaigns are not touched.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `conversion_report.py gate1 --template` (`conversion_decisions.template`) | `conversion_decisions.validate/resolve`, `conversion_extend` (hashed copy) | decisions JSON: optional `retire` list, optional approval `golden_edits` |
| Tz / T0 units (agents) | `conversion_closure.savings_problems`, `conversion_final._savings` | `savings.json`: optional `before`, optional `host` per measurement |

## Confidence Calibration
- **Boundaries touched:** decisions JSON and savings JSON, both optional additions read back by the same validators (round-trip tests: template -> validate -> resolve).
- **Empirical probes run:** one-off regeneration of the grade units fixture showed exactly two changed lines (the new mechanics text), proving T0/Tq text is the only generator output that changed for a campaign without retire findings.
- **Test Completeness Ledger:** see the F5 block; every behavior is `tested`.
- **Confidence-pattern check:** depth: no "yes then finding" round yet; breadth: every ledger row tested.

## Verification (medium+)
- **Surface:** none
- **Runner command:** n/a
- **Evidence path:** n/a
- **Justification (surface=none):** developer machinery (generator libraries and CLI text); no startable UI, API or service surface; covered by unit tests of the libraries and the CLI.

## Internal Architecture Review (architecture-internal-reviewer)
- **Verdict:** build option 1 (extend existing machinery); reject option 2 (panel and own checker).
- **Findings:** (1) high, Rt stop-function leniency not tied to the approved set: **fixed in part, rest disclosed** - the leniency only governs AC record kinds (the stop function cannot see tests); tests an Rt unit removes are now listed BY NAME in the final report ("retired by Rt-F-nn") instead of being explained silently, and a retire unit never has a lock exemption. (2) medium, `golden_edits` shipped without proof: **declined to drop** (learning 6 asks for it); it is optional, absent reads as no, nothing in code lets a unit edit golden files, a no stops nothing, and a negative test pins this. (3) medium, worktree cleanup ownership: **fixed** - only a folder or branch that did not exist before the first attempt is cleaned. (4) low, evidence shape: **already so** (code checks reason and evidence line, a malformed retire finding stops gate 1, judgement stays with the operator).

## Architecture Review (external, glm + openai)
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-09-conversion-generator-retire-and-learnings/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed
- **Findings:** glm low: the worktree retry helper could be inlined - rejected-with-reason (it is shared by two callers and needs its own test).
- **Reconciliation:** option 3 (retire by hand before the campaign) leaves no record in the conversion's own decisions and report; option 2 duplicates decision handling. Decision: option 1.

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Approach and handover coverage sound; main gap: later units are rendered from the pre-retire inventory, promise list and weight rows, so a retirement of a block, scenario, promise or gate would stall them.
- **Findings:** (1) medium, later units built from pre-retire inventory: fixed - the retire text forbids striking anything a scenario, `cli:` block, seam, approved promise or weight row depends on (answer `later`), gate-1 section 6a says so, a test pins it. (2) medium, criterion edit missing: fixed - `remove`/`change` come with the matching criterion edit. (3) medium, retire vs weight rows and `weight.json`/`binding.json` not refreshed: fixed by the rule in (1); the non-refresh is stated in the unit text. (4) medium, `_lost` silently approves: fixed - tests removed by a merged `Rt` unit are listed by name ("retired by Rt-F-nn"). (5) medium, worktree retry vs git's locked "initializing" registration: fixed - double force plus unlocking the registration, test on real git. (6) low, "(default: later)" text: fixed (text now says answer every row). (7) low, version stamp deviation: recorded below. (8) low, `D<n>` marked retire: fixed - refused at gate 1.
- **Known limitations:** the AC-kind leniency of `Rt` units is not tied to a test set (no new checker by handover); the interrupted-`extend` resume after an upgrade refuses on a rebuild mismatch (dfp-grade finished, compliance not initialised).
- **Status:** 8 fixed, 1 disclosed, 0 declined

**Decision (version stamp):** the handover asks for a stamp like `panel_version.json`. Presence-gating is used instead: the `retire` key exists only when the findings file holds retire findings, and T0's text is frozen at init, so an older campaign never proposes retire. A pre-upgrade decisions file without `golden_edits` reads as "no golden edits". `RUNNER_RULES` changes the text of units rendered after the upgrade only.

## External Plan Review (glm + openai)
- **Verdicts:** glm=revise, openai=revise
- **Findings and disposition:** (1) Rt leniency not tied to the approved retire set (openai, high): disclosed - the stop function cannot see tests; removed tests are listed by name in the final report, a retire unit has no lock exemption, and the handover asks for no new checker. (2) worktree timeout cleanup ownership (openai, high; glm medium): fixed - only what did not exist before the first attempt is cleaned, a failing cleanup re-raises the first error, the real `TimeoutExpired` shape is retried. (3) shared-runner text changes every campaign's later units and strands an interrupted `extend` after an upgrade (glm and openai, medium): disclosed in Design Notes (presence gating instead of a version file; dfp-grade is finished). (4) `before`/`host` mixed data in savings (glm, openai): fixed - run time is compared only when both name the same host, otherwise "not comparable". (5) undefined rejection of unanswered retire rows (openai): the decisions file requires an explicit answer per finding row, `validate` refuses a null.

## External Code Review (glm + openai)
- **Verdicts:** glm=revise, openai=revise
- **Findings and disposition:** (1) "gate 1 does not show retirement candidates" (both, high): **not true** - `conversion_report.py` line 212 passes every key of `inp`, including `retire`, into `conversion_gate1.render`; checked by driving the CLI end to end in a throwaway test (section 6a and the template's `retire` list both appear); the committed tests now also drive the CLI (`test_the_gate1_command_shows_a_retire_finding_in_its_own_block_and_the_template_lists_it`). (2) cleanup can remove another invocation's worktree (openai, high): rebutted - `setup_iterate_worktree` refuses a same-slug collision before the add and a slug names one run; the ownership check inside `add_worktree` covers pre-existing state. (3) `worktree prune` is repository-wide (openai, medium): accepted as a known limit, it removes only registrations whose folder is already gone. (4) `Severity:` conflict and an inline `Evidence:` mention (openai, medium): accepted, a conflicting second severity line still stops a retire finding that has two retire marks; mixed severities remain a judgement for gate 1. (5) host label is a class, not a machine id (openai, medium): disclosed, one orchestrator host per campaign. (6) retired tests listed but not counted (openai, medium): the tests are listed by name under their own heading; AC150 is met by that. (7) `record["approvals"]` KeyError on resume (glm): not an issue, every earlier record carries `approvals` (checked in origin/main). (8) golden lock path fixed to `tests/golden` (glm, low): matches the plugins' layout, a missing lock is reported as not found, never as an open point.

## Review Record
- Cascade (spec, code, doubt) ran five rounds on opus; the final round (commit 1b7528cc0) passed with no high finding (code: one medium wording note on `a no stops nothing`, declined: it matches the existing gate-1 wording; doubt: four low notes, rebutted below). A local PR-review preflight blocked on the first `golden_edits` wording as a loosening; the rule was turned into a pure restriction that grants nothing. Round findings that changed code: the retry never caught the real `TimeoutExpired` shape (fixed), `golden_edits` null refused (fixed), a retire unit recording under another unit's id (fixed), the retired-tests listing without a test or heading (fixed).
- Left on purpose: partial-checkout cleanup (only an empty or `.git`-only folder is cleaned), a manual `git worktree remove --force --force` after a second timeout, the heading wording for retired tests.
