# Iterate Spec: close compliance findings G4 and H1

- **Run ID:** iterate-2026-12-08-compliance-g4-h1
- **Type:** change (behaviour-preserving)
- **Complexity:** medium (diff-driven: `cross_component` through `campaign_stop_guard.py`, shared infra)
- **Status:** implemented

## Goal
The compliance audit reports no G4 and no H1 finding, without changing behaviour and without losing a test.

## Acceptance Criteria
- [x] AC1: `triage.jsonl` on this branch holds a status event for `trg-71bbdb84`, so G4 passes after merge.
- [x] AC2: every file over 300 lines is listed in the bloat baseline (H1 passes).
- [x] AC3: the set of collected tests per test root is the same before and after (names and parameters).
- [x] AC4: the two files left over the limit carry `state: exception` with an ADR, at their measured size.

**Pre-build AC record:** `unchanged`, leaving FR-01.11 AC100 (the campaign stop guard) true.

## Spec Impact
- **Classification:** none
- **NONE justification:** file splits, two shortened docstrings, one test-selection list and two baseline rows; no
  requirement's behaviour changes.

## Out of Scope
- Splitting `driver_replay.py` (frozen) and `shipwright_paths.py` (single registry); see the ADR.
- H2 ratchet-down of baseline entries, and a gate that would stop new oversize files from entering at commit time.

## Design Notes
- G4: the status event existed only in the local gitignored outbox; the worktree setup swept it into this branch.
- Test files: the trailing block of tests moves verbatim into a sibling module; shared helpers and fixtures stay in
  the original module and are imported (the repo's existing pattern).
- `campaign_stop_guard.py`: the three diagnostic recorders and the slug helper move to `campaign_stop_records.py`.

## Affected Boundaries
n/a: no serialized format changes. The stop guard writes the same state and log records from the new module.

## Confidence Calibration
- **Boundaries touched:** none (same records, same writers).
- **Empirical probes run:** collected-test comparison per root before/after (first run showed missing tests from two
  moved helpers, fixed, then identical); targeted run of the split modules (first run caught a lost autouse fixture,
  fixed); `bloat_baseline.scan` against the baseline returns no unlisted file.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | 1 | stop guard decides and records as before after the module split (composition of guard, records, state, hook) | tested | `shared/tests/test_campaign_stop_guard*.py` and `plugins/shipwright-iterate/tests/test_campaign_stop_guard_hook.py` PASSED |
  | 2 | no test lost or added by the splits | tested | per-root collection comparison: identical |
  | 3 | design gate CLI and compliance refresh decisions unchanged (docstring edits) | tested | design root 262 passed, `test_compliance_refresh*.py` PASSED |
  | 4 | no oversize file is missing from the baseline | tested | `bloat_baseline.scan` minus baseline paths is empty |

- **Confidence-pattern check:** two "looks done" states were disproved by a probe (collection diff, then a real run);
  F0 over the full suite is the last probe.

## Verification (medium+)
- **Surface:** none (no UI, API or message contract); reason: behaviour-preserving file moves.

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** low
- **Summary:** plan sound; the stop guard now imports a second module and its hook fails open, so check the installed cache.
- **Findings:** cache-sync risk (medium): fixed, delivery step runs `check_plugin_cache_sync.py --strict` after the sync;
  baseline row order (low): fixed; marker comparison (low): disclosed; shared fixtures into conftest (low): declined,
  the repo imports between test modules already; reason-code assertion (low): declined, the existing runtime test
  checks logged codes against the catalog; triage card per exception (low): declined, the ADR names both triggers.
- **Known limitations:** AC3 compares test names and parameters, not markers; the reviewer checked markers by hand.
- **Status:** 2 fixed, 1 disclosed, 3 declined

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** fix justified; would baseline the stop guard instead of splitting it.
- **Findings:** baseline the stop guard (medium): declined, the moved functions are one coherent group (diagnostic
  records), covered by the guard and hook tests, and both external reviewers approved splitting; incoherent test
  cuts (low): fixed, one sibling docstring now names what it holds; missing commit-time gate (medium): fixed by
  filing `trg-138d66c6`; limit raise (low), review order (low), security (low): no action needed.
- **Known limitations:** H1 can recur until `trg-138d66c6` is decided.
- **Status:** 2 fixed, 1 declined

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-08-compliance-g4-h1/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed
- **Findings:** name what re-opens each exception (low): already in the ADR; cheaper all-baseline option (low): rejected.
- **Reconciliation:** the plan had rejected baselining all 13 files; both reviewers agree.

## External Plan Review
- **Verdicts:** glm=approve · openai=revise
- **Findings:** audit evidence for G4/H1 (medium): done, both checks run on the tree and pass; fixture and `slow_git`
  preservation (medium): full F0 plus a check of autouse fixtures in all eight originals (only one has any);
  moved names (low): searched, only `FAILOPEN_REPORT_AT` is used from outside and stays importable.

## Review order, stated
The splits were built before the plan reviews ran: the run was first scoped as a small clean-up and became medium
when the diff reached the stop guard. Reviews therefore judge a built plan.
