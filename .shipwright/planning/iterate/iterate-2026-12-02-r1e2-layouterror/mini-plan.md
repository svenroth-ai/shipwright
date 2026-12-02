# Mini-plan: R1e-2 — every module answers LayoutError by its role (BRIEF 12.c, 12.e)

Run: `iterate-2026-12-02-r1e2-layouterror`. Campaign BRIEF `.shipwright/planning/campaigns/2026-11-14-root-files-into-shipwright-dir-BRIEF.md`, items 12.c, 12.e and 16. R1e-1 (the hook matrix) merged as #1160.

## Steps
1. `LayoutError.say(who)`: one stderr line, so a fail-open caller reports the fault in one call.
2. Gates (fail closed): the two AC ratchets, `fr_split`, `validate_adoption`, `brief_dir_intake`, `brief_resume_guard`, `iterate_test_results`, `known_failures`, compliance A4 and `load_audit_config`.
3. Hooks and readers (fail open, say why): `suggest_iterate`, `session_start_using_shipwright`, `master_stop_check`, `required_checks_state`, `check_file_size`, `iterate_worktree_gate`, `rtm_gate_support`, `warning_followups`, `iterate_tests_block`, `_run_id_resolve`, `update_build_dashboard`, `generate_handoff_on_stop` (partial handoff).
4. Event appends: `require_writable_layout` refuses with the fix text; `evidence_refusal` refuses; readers get `legacy`, `events_sentinel` declares nothing and writes nothing.
5. Foreign-root probes: `nested_project_detector`, `setup_adopt`, `finalize_security_compliance`.
6. `compliance_input_state.producer_inputs` keeps both places.
7. Tests: `shared/testkit/layout_states.py` builds the state; `shared/tests/test_layout_error_handling.py` plus one file in each of the six plugin roots (adopt, compliance, iterate, run, security, test). Measured against `main`: 9 of 12 first shared cases fail there.
8. `docs/hooks-and-pipeline.md`: the answer per role.

## Size caps
Seven baselined files (`check_file_size` 302, `generate_handoff_on_stop` 439, `group_a` 455, `audit_detector` 352, `update_build_dashboard` 619, `brief_dir_intake` 300, `master_stop_check` 297) must not grow; their handlers are one-liners and the pre-commit anti-ratchet agrees.

## Not here
The matrix's stateful scenarios (R1e-2b), `rel_at(commit=None)` and the pre-commit index read (R1e-3), the WebUI and leadwright cards (R1e-4).
