# Mini-Plan

Run-ID: iterate-2026-12-08-compliance-g4-h1

## Files
- 8 test modules over 300 lines: move the trailing test block into a new sibling module each; keep helpers and
  fixtures in the original and import them. Add the 3 new changelog modules to the `slow_git` `mark_files` list.
- `shared/scripts/lib/campaign_stop_guard.py` (311): move `slug_of`, `note_ownership_lost`, `record_unreadable`,
  `record_failopen` and `FAILOPEN_REPORT_AT` into new `campaign_stop_records.py`.
- `compliance_refresh.py` and `check-design-gates.py` (301 each): tighten one docstring paragraph.
- `driver_replay.py` (frozen) and `shipwright_paths.py` (single registry): baseline `exception` entries plus ADR.
- G4: ship the swept triage status event.

## Work breakdown
1. Record the collected test set per root. 2. Split tests; compare the set. 3. Split the guard; run its tests.
4. Baseline entries and ADR. 5. F0 full.

## Test strategy
No new behaviour, so no new tests. Proof is the identical collected set, green affected roots and a full F0.

## Alternative approach
Add all 13 files to the baseline as exceptions: one config edit, no code moves. Rejected because it turns the size
limit into a log of whatever grew, and 11 of the 13 split or shorten cheaply.
