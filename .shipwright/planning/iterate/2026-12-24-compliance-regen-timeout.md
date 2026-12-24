# Iterate: the evidence regeneration gets enough time

- **Run:** iterate-2026-12-24-compliance-regen-timeout
- **Type:** bug
- **Complexity:** small
- **Status:** draft
- **Requirement:** FR-01.09 (a release refreshes its evidence documents).

## Problem
`finalize_iterate._update_compliance` stops the generator after 60 s. On this repository it takes about three minutes
(about 900 git processes on Windows), so iterates silently skipped the regeneration and the release refused to tag.

## Change
The limit is 600 s.

## Acceptance Criteria
- [ ] The regeneration is given at least 600 s.

## Limits
The generator stays slow; the process count is not reduced here.

## Test Completeness Ledger
| Behaviour | Test | State |
|---|---|---|
| The generator gets at least 600 s | `shared/tests/test_finalize_iterate_compliance_error_detail.py` | tested |

## Verification
- **Surface:** cli (the real generator run on this repository finishes through the changed function).
