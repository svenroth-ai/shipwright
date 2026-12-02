# Iterate Spec: r1e2c-layouterror-gaps

- **Run ID:** iterate-2026-12-02-r1e2c-layouterror-gaps
- **Type:** change
- **Complexity:** medium. About ten modules in five plugin roots change what they print or refuse on a faulty layout; one test inventories ~90 resolver callers; no file moves.
- **Status:** implemented

## Goal
R1e-2 (#1164) left gaps that the root-files campaign cannot carry into R3 (BRIEF 16/17). Two copies of a moving file, or an unfinished move, raise `LayoutError`; these places still treated it as "nothing there", swallowed it, or crashed on it.

## Design
1. **Adopt event seeder** (`event_seeder._drops_layout`) refuses with the fix text (`SystemExit`) instead of guessing the layout; it is a write path. `generate()` calls it once at the top, so the refusal comes before any file is written.
2. **Orchestrator events:** `_run_id_of` says a `LayoutError` and returns `unknown-run`; the two best-effort recorders (`pipeline_migration`, `compliance_update_failed`) report a non-zero exit of `record_event.py` to stderr, like `_emit_phase_event` already does.
3. **Caller inventory** (AST based: a real `except ... LayoutError` handler whose body does more than `pass`, or a `layout_fault(...)` call; a mention in a comment or docstring does not count. It proves someone looked, the per-module tests pin the answers) (`shared/tests/test_layout_error_inventory.py`): every production file that calls the resolver names `LayoutError` (or asks `layout_fault`) or is in `PROPAGATES` with the reason a propagating exception is right. A new caller in neither place fails; a listed file that now handles it, or no longer calls, fails too.
4. **Compliance audit `--only`:** a partial run without group A refuses (`import_gate_error`, exit 3) while the audit config is in two places, instead of running on defaults; A4 still reports it in a full run.
5. **SessionStart** checks every moving key (one odd file never silences the hook) and prepends each fault to the model's context; a fault in any moved file makes the folder a Shipwright project.
6. **Teardown:** `absorb_wt_drops` and `commit_event_followup._seal_drops` ask `layout_fault` first and say two sync configs instead of reading them as a legacy log (drops stay, said aloud).
7. **PR Review trust rule:** `shared/scripts/hooks/` is a sensitive path, like the plugin hooks. This is a separate trust-boundary change (found by the R1e-2 PR Review: hooks enforce size, required checks and iterate suggestion), named here so it is reviewed on its own.

## Acceptance Criteria
- [x] AC1: The adopt seeder refuses on two sync configs with the fix text.
- [x] AC2: A `LayoutError` in `_run_id_of` and a refused best-effort event are said on stderr, not dropped.
- [x] AC3: The inventory test fails on an unlisted caller and on a stale or now-handled entry.
- [x] AC4: A partial audit run refuses on a faulty audit config; SessionStart names a fault in any moved file; absorb/seal say it.
- [x] AC5: `shared/scripts/hooks/*` matches the sensitive-path rule.

## Spec Impact
NONE for behaviour of a healthy project. The one deliberate change to a healthy flow is item 7: a PR that touches only `shared/scripts/hooks/` now needs the PR Review, like a plugin hook (pinned by `test_review_record_tier.py`, including the decision entry point).

**Accepted.** The inventory is per file (one handler covers every call in the file); the per-module tests pin the answers. A mixed `--only A,B` run on a faulty audit config reports the fault through A4 and still runs B on defaults; only a partial run without A is refused.

## Out of Scope
Stateful matrix scenarios (R1e-2b), `rel_at(commit=None)` and the pre-commit index read (R1e-3), WebUI and leadwright cards (R1e-4).
