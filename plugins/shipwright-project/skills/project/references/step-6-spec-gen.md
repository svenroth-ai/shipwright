# Step 6: Spec Generation

See [spec-generation.md](spec-generation.md) for file formats.

**Goal:** Write spec files for each split directory.

## Context to read

- `{initial_file}` - The original requirements
- `{planning_dir}/shipwright_project_interview.md` - Interview transcript
- `{planning_dir}/project-manifest.md` - Split structure and dependencies
- `{planning_dir}/intent.md` - the capabilities and key scenarios every FR hangs under (Step 1b; **no FR is written before it exists**)

**Guard first (blocking; not for an Extension of a project that has no `intent.md`, which keeps the seven-column FR table without `Capability` and has no scenario paths):** `uv run "{shared_root}/scripts/tools/intent_write.py" ready --project-root "$(pwd)"` must exit 0 (it also
lists the capability ids the `Capability` column takes). Exit 1 means the intent is missing, unparseable, or lacks a purpose, a capability or a key scenario (the stderr line says which): a resumed session goes back to Step 1b, it never writes a requirement around it.

For each split that needs writing:
1. Write `spec.md` using the guidelines in spec-generation.md. Every FR row names exactly one capability of `intent.md` in the
   `Capability` column, and the spec gets a `## Scenario paths` table (SCN id | the FRs of this split it passes). A requirement that fits no
   capability means the intent is missing something: go back to Step 1b (nothing is confirmed yet: statuses are set last, at Step 8), never leave the cell empty. A re-draft keeps the ids of unchanged capabilities and scenarios and gives new ones the next free number, but re-check every `Capability` and `## Scenario paths` cell afterwards. An Extension whose `intent.md` already holds confirmed elements uses the change flow, not Step 1b.

2. **Scope gate (blocking):** before an FR counts as finished, it must pass the capability test and the form checks in
   [step-6-fr-scope.md](step-6-fr-scope.md). Do not leave Step 6 while any FR fails.

**Checkpoint:** Spec file existence, and `fr_scope_check.py` exits 0 on every written `spec.md`.
