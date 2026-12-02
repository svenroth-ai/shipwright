# Iterate Spec: r1e2-layouterror

- **Run ID:** iterate-2026-12-02-r1e2-layouterror
- **Type:** change
- **Complexity:** medium. About 30 modules in six plugin roots answer a new failure state; hooks and gates change what they print and exit with; no file moves.
- **Status:** implemented

## Goal
Second R1e PR of the root-files campaign (BRIEF items 12.c, 12.e and 16). Two copies of a moving file, or a move that did not finish, make `shipwright_paths.path()` raise `LayoutError`. About 60 modules were rewritten onto `path()` in R1c-2, and most of them never planned for that exception. After R3 a project can be in that state, so each module must answer it by its role. A guess would be wrong, a bare traceback would alias with "blocked" (Python's exit 1), and a silent swallow would hide the state from the operator.

R1e split (this run, BRIEF 16):
- R1e-1: the hook matrix (merged, #1160).
- R1e-2: this PR, `LayoutError` handling per module (12.c, 12.e, A4 with two copies, the foreign-root probes).
- R1e-2b: the matrix's stateful scenarios, then the probe's report `scope` leaves `idle` (the binding R3 precondition, BRIEF 16 (a)).
- R1e-3: `rel_at(commit=None)`, the pre-commit `--staged` index read, the literal guard, the anti-ratchet traceback.
- R1e-4: the WebUI and leadwright cards.

## Design
One rule, three roles. A new method `LayoutError.say(who)` writes one `[shipwright:<who>] <fix text>` line to stderr, so a fail-open caller reports the fault in one call.

1. **Gates fail closed** with the fix text and their infra exit, never a bare traceback:
   - `check_ac_ratchet_f0` and `check_ac_coverage_ratchet` (the baseline was resolved before the `try`: exit 1 aliased "blocked"; now infra, exit 2);
   - `fr_split` (exit 2), `validate_adoption` (a finding, exit 1 with JSON);
   - `brief_dir_intake` (a `layout_error` refusal) and `brief_resume_guard` (fails closed: a run config nobody can read may record a package);
   - `iterate_test_results.read_current_evidence` (its declared `EvidenceError`);
   - `known_failures.load_accepted_baseline` (present and malformed: a baseline never widens what it excuses);
   - the compliance audit: `load_audit_config` hands the fault to A4 instead of aborting the audit, and A4 FAILS on two copies of a declared config (unverifiable is never a skip, 4.7.5).
2. **Hooks and readers fail open and say so**:
   - `suggest_iterate`, `session_start_using_shipwright`, `master_stop_check`, `required_checks_state` (env value or default), `check_file_size` (default limit), `iterate_worktree_gate` (does not arm), the RTM gate (default threshold plus a warning), `warning_followups`, `iterate_tests_block`, the run-id resolver (next source);
   - `generate_handoff_on_stop` writes a partial handoff that names the fault, so the next session is told what to fix. Before, any config in two places skipped the whole handoff;
   - `update_build_dashboard` renders without the table; the Stop hook's dashboard handler is no longer silent about a layout fault.
3. **Event appends are refused, never guessed** while the sync config is faulty: `require_writable_layout` raises `UnsupportedEventsLayout` with the fix text (a guessed `legacy` could split the log of a drops repo); `events_layout` still answers `legacy` for readers, `events_sentinel` declares nothing and writes nothing, each says so once per process.
4. **Probes over a foreign root** treat the state as "a Shipwright project is there": `nested_project_detector` (a child with two copies is a marker, the scan goes on), `setup_adopt` (hard stop "already adopted"; both copies listed as artifacts), `finalize_security_compliance` (pipeline mode).
5. `compliance_input_state.producer_inputs` keeps both places as inputs, so neither is rewound unseen. `_iterate_run_id.own_entry_file_is_corrupt` already fails closed and is pinned by a test.

**Why loosening is acceptable** for the fail-open enforcers (RTM gate, `check_file_size`, `required_checks_state`, `iterate_worktree_gate`, `master_stop_check`): each reads one value from a config that cannot be read; a hook never guesses which copy is current, so it uses its shipped default and says so on stderr. The authoritative checks run again in F11 and CI on a tree that has one copy. Evidence producers are different and fail closed (`evidence_refusal` refuses on a faulty sync config). `session_start` treats two copies as a project and tells the model.

**Accepted trade-offs.** `iterate_worktree_gate` not arming is deliberate: a layout fault must not lock the operator out of editing the files that fix it, and its stderr line says the guard is off. Each hook run is a new process, so the line repeats on every run while the fault lasts; that is intended (nobody should add a silencing flag). The merge-time backstop for a committed two-copy tree is the compliance audit (A4 FAIL) and the role-1 gates, which fail closed.

**Size caps.** Baselined files (`check_file_size`, `generate_handoff_on_stop`, `group_a`, `audit_detector`, `brief_dir_intake`, `update_build_dashboard`, `master_stop_check`) do not grow; their handlers are one-liners.

## Acceptance Criteria
- [x] AC1: Each gate in role 1 exits with its infra code (or its documented refusal) and the fix text on two copies, never a traceback.
- [x] AC2: Each hook and reader in role 2 goes on with its safe value and one stderr line that names `both_copies`. The handoff is written.
- [x] AC3: A foreign root with two copies is a marker, not a crash of the scan (role 4).
- [x] AC4: Event appends (refused) and the baselines never guess (role 3 and the baseline rule).
- [x] AC5: Every case fails on the pre-change tree: 9 of the first 12 shared cases at the first measurement; the other three were already caught by a last-resort handler and are now pinned.

## Spec Impact
NONE. No file moves and no state a healthy project can reach changes. Output and exit codes change only for a state that was a traceback, a silent skip or a misleading exit before.

## Out of Scope
- The matrix's stateful scenarios (R1e-2b), `rel_at(commit=None)` and the pre-commit index read (R1e-3).
- The WebUI and leadwright cards (R1e-4).
- The consumer templates being fail-closed before a consumer moves its baseline (R1d-2/R3).
