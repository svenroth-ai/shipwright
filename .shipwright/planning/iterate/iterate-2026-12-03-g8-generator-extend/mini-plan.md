# Mini-plan: G8 generator `extend` and the append command for loop units

Run: iterate-2026-12-03-g8-generator-extend. Campaign dfp-generator unit G8. FR-01.11; new ACs AC85 to AC88.

## Goal
After gate 1 and the operator's validated decisions file, `conversion_campaign.py extend` appends Ts (if T0 planned a seam), T1, Tp, T2..Tn, Tw, Tr, Tz and the fix-wave units to the running loop and clears the hold. The append is a general command of the claim tool (`loop_claim.py add-units`).

## Approach
1. New `shared/scripts/lib/add_units.py`: `add_units` under `loop.lock`: refusals first (kind, finalized, duplicate or claimed id incl. case-fold, input carrying status/claim, bad depends_on, merged-graph validation via `validate_dependency_graph`, differing existing rows or spec files, no hold to clear), then writes in the order spec files, campaign.md, status.json, loop_state.json LAST (each atomic), so a unit is claimable only when everything it needs exists; a retry heals leftovers. The hold is cleared in the same write (`gate_hold.clear_in_state`, the one clearing rule, factored out of `clear_hold`). `status_lock(campaign_dir)` gives `campaign_progress.py` (start, update-status) the same `loop.lock`, so concurrent updates and appends serialize. Campaign status `complete` becomes `active`.
2. `loop_claim.py`: import + `register_parser` + one dispatch entry (net +3 lines, cap 540).
3. New plugin modules `conversion_extend_units.py` (unit texts from the definition, T0's inventory and the resolved answers; free text quoted as data) and `conversion_extend.py` (readiness checks: loop held and finalized-not, every unit merged, T0's merge an ancestor of HEAD; session lock fresh; answers copied once, validated by `conversion_report.py decisions --json` on the copy, recorded with check code and hash and `--confirmed-by`; every approval must be yes; append; a re-run uses the record). `conversion_campaign.py extend` subcommand.
4. Docs: reference section in `campaign-step-gate-hold.md`; ACs in spec.md.
5. Tests: shared `test_add_units.py` (append, refusals, wave blocked, stores agree, interrupted at each step, CLI), plugin `test_campaign_append_units.py` (byte-equal to init output, concurrent update-status vs append with real processes, unit builder), `test_conversion_extend.py` (full lifecycle with the real gate document and decisions command, refusals, resume from record).

## Decisions taken (brief is normative; gaps resolved here)
- Hold cleared AFTER the units are in, in the same write: a crash can never leave "units missing, hold gone" (which would let next-batch finalize).
- Any approval answered `no` refuses extend (the plan rests on all five); the operator answers again or abandons.
- "Agent-written file" cannot be detected by code: `--confirmed-by` is required and recorded; stated limit.
- Ts exists iff the inventory's subprocess map has a `seam` plan; extraction units = distinct `cli:` targets of the inventory (sections and parts). `unit_profile: thin` only lowers the unit complexity (as in G6).
- Wave units: one per finding with "fix" and one per weight row resolved to write_promise / remove / remove_if_tp_test; each depends on Tz only.

## Risks
- Reading the live decisions file twice: avoided by copying the bytes once and validating the copy.
- loop.lock now guards status.json writes in `campaign_progress.py` (30 s timeout, traceback on timeout).

## Done when
The tests above pass; ruff, verify_local, F0 and F11 green.
