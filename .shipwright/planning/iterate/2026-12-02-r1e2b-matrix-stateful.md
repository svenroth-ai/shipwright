# Iterate Spec: r1e2b-matrix-stateful

- **Run ID:** iterate-2026-12-02-r1e2b-matrix-stateful
- **Type:** change
- **Complexity:** medium. A new shared module and three edited ones (hook matrix, fixture, probe) plus tests; no plugin hook and no file moves.
- **Status:** in progress

## Goal
The hook matrix (R1e-1) runs every registered hook once per tool in an idle migrated project: no running iterate, no armed worktree gate, no review transcript. The hooks that read those states are the ones that touch the moved files in a real session, so R3 cannot rest on idle alone (BRIEF 14.6, 16(a)). R1e-2b adds the stateful scenarios and flips the probe report `scope` off `"idle"`, the binding R3 precondition.

## Design
1. **`shared/scripts/lib/hook_matrix_states.py`** (new): `State(name, events, apply, in_worktree, prompt)`. Five states, each given only to the hook events it concerns: `iterate-active` (the session run pointer and a linked worktree, hook cwd = the worktree; every event), `gate-armed` (the gate marker file; PreToolUse and UserPromptSubmit), `slash-command` (a `/shipwright-iterate` prompt; UserPromptSubmit), `review-transcript` and `review-failed` (a review subagent transcript with and without a parseable reply, plus the run `reviews.json`; SubagentStop). States are built from files and git, never by running a hook under test.
2. **Matrix and fixture:** `stdin_for` / `run_hook` take a state (cwd and prompt); `copy_fixture` applies it AFTER the copy (a linked worktree holds an absolute path), for the migrated run and the legacy control alike, so a block that the legacy layout shows too is not counted.
3. **Per-PR test:** every distinct hook runs in every state it concerns (`no_harm_in_each_project_state`), same violation rules. Non-vacuity tests prove the states are real: the armed gate denies a main-tree edit, the slash prompt arms the gate, the transcript is salvaged and the failed one is not, the iterate state has a linked worktree and a pointer.
4. **Probe:** runs every entry in idle and in each state it concerns; each result names its `state`; `scope` is computed from the states that actually ran, in the fixed order of `STATES` (`idle+iterate-active+gate-armed+slash-command+review-transcript+review-failed` when a ref has hooks for every event; a state no hook of the ref concerns is not claimed). R3 requires more than `idle` and can reconcile the label against the per-result `state`.
5. **Worktree harm counts:** when the hook runs in the linked worktree, `violations` is also run with the worktree as the project (stub, moved files, root copies, temp residue, index and HEAD); a moved file deleted there is a finding.
6. **A state that cannot be built** raises `StateError` (a `ValueError`): the probe exits 2 with the state named, the per-PR test fails; never a silent idle run. State names are unique (asserted at import).
7. **Drift guards:** the marker name and the run pointer are hand-built copies of the producer rules (an old release hook must not set up the state it is judged on); tests compare the marker name with `iterate_worktree_gate_state._marker_path` and let the real `pointer_worktree_root` resolve the worktree from the pointer.

## Acceptance Criteria
- [ ] AC1: The matrix runs each distinct hook in the active-iterate, armed-gate, slash-command and review-transcript (parseable and failed) states it concerns, with the same no-harm rules.
- [ ] AC2: A state is applied to the migrated fixture and to the legacy control, so only harm that the migrated layout adds is counted.
- [ ] AC3: Non-vacuity: the armed state denies a main-tree edit; the slash prompt arms the gate; a parseable transcript is salvaged and a failed one is not; the iterate state has a linked worktree and a run pointer.
- [ ] AC4: The probe runs the states and reports a `scope` that names them (not `idle`).

## Spec Impact
NONE. Test and tooling only; no behaviour of a plugin changes.

## Accepted limits
- The states use the file formats of THIS tree. A ref that reads them differently runs that state as idle; the probe is for reviewed release refs (documented in its docstring).
- The legacy control gets the same state. The run pointer and the gate marker are not moved by R3, so they sit at the same place in both layouts. A hook that denies because of the state (the armed gate) denies in both layouts, so for that hook only file harm and `LayoutError` are judged, which is what the test asserts; the gate denial itself is proven by a non-vacuity test.
- Each invocation gets a fresh fixture copy (migrated and legacy), so a hook that consumes a marker or updates `reviews.json` cannot change a later case.
- Cost: `iterate-active` is given to every event, so the per-PR state test runs about 127 more hooks (about 80 s on four workers) and the probe about four times its idle cases. Combined states (iterate-active with gate-armed) are out of scope.

## Out of Scope
`rel_at(commit=None)` and the pre-commit index read (R1e-3), the WebUI and leadwright cards (R1e-4). Scenarios for the Codex runtime and for a half-written transcript are not added: the idle matrix already runs the codex manifests, and a hook that reads a transcript treats an unreadable one as empty (its own tests).
