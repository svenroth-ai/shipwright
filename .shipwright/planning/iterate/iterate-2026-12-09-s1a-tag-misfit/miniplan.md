# Mini-plan: S1a honest tag removal and lost-link record (medium)

Problem: the F11 tag gate (`tag_binding_gate`) only sees a tag go when a test becomes fully untagged. A swap of FR-A for FR-B, one of two tags dropped, or a deleted test loses a (test, requirement) link silently.

Change (all in `shared/`):
1. `lib/reason_codes.py`: closed code `tag-misfit` (family test_exemption); new non-exemption families `verdict` (accept/refuse) and `operator_decision` (deliberately-uncovered, lost-link-share).
2. New pure pass `verifiers/_tag_binding_lost_links.py`, called from `_tag_binding_core.evaluate`: lost link = (test, FR) at merge-base, absent at head; move = new head test with the same body, same FR, at least the same criteria; deleted test = lost; reclassified-infra and retired-FR links excluded. Findings: lost-link, lost-link-uncovered (requirement and criterion level), lost-link-share, bad-misfit-record. An accepted tag-misfit lifts `tag-removed`. Reuses the existing `units_by_test` and the infra pass (origins exposed).
3. `lib/misfit_records.py`: the verdict lives in `reviews.code.misfit_verdicts` of the run's review file (exemption-record shape, kind verdict), bound to `reviewed_commit` via `review_attestation._commit_is_current`; operator decisions in `operator_records`. Conflicts honour neither.
4. `tools/record_misfit_pass.py` writes both (record_review_pass.py is at its bloat ceiling).
5. `tag_binding_gate.py`: reads the review record at the commit under test and `tag_binding.lost_link_share_max` (new, `shared/config/conventions.json`, default 0.10, one denominator = all merge-base links of real tests, per change).
6. Docs: hooks-and-pipeline, F5c/F11 references, convention drop.

Tests: pure (`test_tag_binding_lost_links.py`), real git + collector (`..._gate.py`), CLI round trip; red on main by construction (new vocabulary/params; real-git swap test fails on main).

Risks: a deleted tagged test now needs a tag-misfit record (by spec). Verdict authenticity is as strong as the existing 3f-bis attestation (recorded_by + commit binding), not stronger.
