# Iterate Spec: r3-flip (R3-0, the writer switch, off)

- **Run ID:** iterate-2026-12-03-r3-flip
- **Type:** change
- **Complexity:** small (classifier estimate; about 30 changed lines of code plus tests). One resolver switch behind every moving file's lookup (shared infra), a new `LayoutError` code, a write helper. Inert while the switch is off.
- **Status:** in progress

## Goal
Campaign `root-files-into-config`, step R3 (flip), first inert part (**R3-0**). The writers of the moving files still create the root file, because `shipwright_layout.locate` answers the root when a file exists nowhere (state table row 1). The flip needs one switch that makes that answer the new place, plus the abort the BRIEF calls for (4.7.3, 14.7): a real root file with no migrated copy must stop a flipped release instead of being read or recreated. This PR ships the switch **off**, so behaviour is exactly today's; R3-4 turns it on together with the version bump, with the operator's go and sessions paused.

R3 split agreed with the operator 2026-12-03 (R3-0 to R3-3 prepared while campaigns run; R3-4 only on the operator's go with a pause): R3-0 switch and abort (this), R3-1 carriers readable in both layouts, R3-2 writers create their folder (`path_for_write`) and callers handle the new abort, R3-3 boundary allowlists and containment, R3-4 the flip.

## Design
1. `shipwright_paths.FLIPPED = False` (module constant, one object across the import aliases). `path()` passes it to `locate(..., flipped=FLIPPED)`.
2. `shipwright_layout.locate(flipped=...)`: with `flipped` false the R1 table is unchanged. With it true: a moving file that exists nowhere resolves to the new place; a real (non-stub) root file with no migrated copy raises `LayoutError("root_after_flip")` (message names both paths, the migration page and the downgrade). Every other row (both copies, stub rows, stub at new path, non-moving files) is unchanged.
3. `shipwright_paths.path_for_write(key, root)`: `path()` plus `parent.mkdir(parents=True, exist_ok=True)`, for writers; readers never call it (a read-only tool must not create folders in a repo it inspects). R3-2 moves the writers onto it.
4. The state table in the `shipwright_layout` docstring gains the `flipped` column text.

## Acceptance Criteria
- [ ] AC1: With the switch off (shipped state) a file that exists nowhere resolves to the root and a real root file is found at the root, for every moving key.
- [ ] AC2: With the switch on, a file that exists nowhere resolves to the new place for every moving key; a non-moving file (the event log) is unaffected.
- [ ] AC3: With the switch on, a real root file with no migrated copy raises `LayoutError` code `root_after_flip` naming the new path and the migration page; both copies and the stub rows keep their R1 answers.
- [ ] AC4: `path_for_write` creates the new folder when the file lives there and never creates `.shipwright/config/` for a root-resident file; `path()` creates nothing.

## Spec Impact
NONE: infrastructure of an approved campaign (BRIEF 5 R3, 14.7); no requirement text changes. Owning requirement FR-01.11 (project files layout resolver).

## Hand-offs to R3-2 to R3-4 (doubt review, 2026-12-03)
- R3-2: re-check every `LayoutError` handler (about 25: `events_sentinel`, `events_layout`, `setup_adopt`, `rtm_gate_support`, `check_file_size`, ...) for `code == "root_after_flip"`: each reads the new code as "two copies", and the flip makes it apply to every unmigrated repo on the machine. `path_for_write` has no main-root variant yet (model_config writes at the main root).
- R3-3: symlink containment check before any writer moves onto `path_for_write`.
- R3-4: the hook matrix needs a case "flipped plugin, legacy-layout repo", judged on its own (no exit 2, no block, no traceback), not used as a control; the cache sync (`check_plugin_cache_sync.py --strict`) is a hard step because a half-synced cache with the switch on fails with `TypeError` in every caller; the pause of every session is mandatory, not advice (an old writer and a flipped writer would split an absent file between the two places, which `both_copies` then reports).
- Done here: the fix text names the way out of a stale regenerated root file (delete it); a test ties `FLIPPED` to `FLIP_RELEASE`.

## Out of Scope
Turning the switch on, `FLIP_RELEASE`, the version bump, migrating this repo (R3-4). Moving writers onto `path_for_write` and the hook handling of `root_after_flip` (R3-2). Carrier files (R3-1). Boundary allowlists and containment (R3-3).
