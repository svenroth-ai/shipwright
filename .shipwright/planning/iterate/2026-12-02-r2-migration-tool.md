# Iterate Spec: r2-migration-tool

- **Run ID:** iterate-2026-12-02-r2-migration-tool
- **Type:** feature
- **Complexity:** medium. One new tool (two small library modules and a CLI), tests, one migration page, one wording change in CLAUDE.md. No existing behaviour changes: nothing calls the tool until R3.
- **Status:** in progress

## Goal
Campaign `root-files-into-config`, step R2 (BRIEF 4.1, 4.4, 4.6, 4.7 items 3 and 4, 14, section 5 "R2"). R3 moves the root files into `.shipwright/config/`. The tool that does the move, and the way back, must exist, be tested and be documented BEFORE R3, and R3 must not need a design decision. R2 ships the tool and its page; it is not run on a real repo before R3 (the writers still target the root, so a real run now would recreate root files and produce two copies).

## Design
`shared/scripts/tools/migrate_root_files.py` (CLI) over `lib/root_files_plan.py` (what to do, read-only) and `lib/root_files_apply.py` (doing it). It mirrors `migrate_events_folder.py`: per FILE so a half-migrated repo converges, `git mv` for tracked files and a rename for untracked ones, never overwrites, prints one JSON object, changes the working tree and the index only (the caller commits). Exit 0 = done, nothing to do, or a clean dry run; 1 = refused (data or gate); 2 = bad arguments, git or filesystem trouble.

1. **What moves:** every registry row that `moves`, is not retired and is not derived, to its row target (`.shipwright/config/`, and `dev_server` to `.shipwright/runtime/`). `shipwright_test_results.json` is derived: never migrated as content, listed as `derived_skipped` (the next run regenerates it at the new place). Locks, `.tmp` files and the event log are never touched (a held lock must not move; the root `*.lock` files stay until R4). The tool only handles exact registry names, so a lock or temp name can never match; a test pins that the registry's `fixed_tmp` column matches what the writers build.
2. **Per file:** only at the old place = move; only at the new place = already moved; both with identical bytes = the old twin is dropped (`git rm`); both with different bytes, or a symlink at either place = refused, nothing moved (exit 1). A root run config that is a pointer stub (`shipwright_pointer.classify`) and has no new copy is an incomplete migration: refused with the recovery text, never read as empty.
3. **The stub:** the run config moves last; after it the tool writes the pointer stub at the root (`shipwright_pointer.render(flip_version)`) and stages it. `--flip-version` names the release that carries the writer flip; the stub's text is for humans only.
4. **Gates for a real run (`--apply`; the default is a dry run that lists the plan and every gate):** (a) `git check-ignore` (the R1d-2 probe in a throw-away repo) says no new path is ignored, and cannot fail to answer; (b) `--flip-version` is given and the installed plugin is at or past it (the `shipwright-run` plugin version, read from the checkout the tool sits in or the newest cached copy; a pre-release does not count); (c) `--gate-confirmed`: the operator states that this repo's readers and writers (CI, WebUI, teammates, cached plugins) are on the dual-read version and writes are stopped; (d) no iterate run pointer and no second worktree. A missing gate is `refused_gate` with the list of what is missing; the dry run reports the same list and still exits 0.
5. **`--reverse`:** new to root, for rollback. It first removes the stub; it refuses when the root run config is not a stub but a new copy exists (an overwritten stub: keep the root copy for inspection, the migrated copy is the source of truth), and refuses when the installed plugin is at or past `--flip-version` unless `--plugin-downgraded` says the plugins were rolled back (otherwise the post-flip hard abort fires on the root file the rollback just created).
6. **CLAUDE.md and AGENTS.md `@imports`:** the dry run lists every `@shipwright_*` import of a moving file (line, old, new). `--apply` rewrites them only with `--rewrite-imports` (the operator's consent; these files are human-owned) and preserves line endings; without it the result carries `imports_pending`. `--reverse` rewrites back.
6a. **The flip release is a constant of the tool** (`root_files_gates.FLIP_RELEASE`, `None` until R3): a real run in either direction is refused while it is `None`, and a typed `--flip-version` must equal it. This enforces "not run before R3" instead of trusting the operator's typing.
6b. **Order and safety (review round 1):** a tracked twin with uncommitted changes is refused (`refused_uncommitted_change`, exit 1) instead of dropped, so staged work is never discarded; every other file moves first, the run config after them, the stub is created last with exclusive create and must be staged (else exit 2); an edited, too-new or new-place stub is refused; an untracked file the project ignores is moved but not staged; the derived `test_results` old copy is deleted; a reverse needs the same operator statement; rewritten imports are staged; a non-UTF-8 CLAUDE.md or AGENTS.md is reported as skipped.
7. **Docs:** `docs/migrations/root-files-into-config.md` (what changes, the gate, the steps, rollback, recovery from an interrupted move and from an overwritten stub, supported reader/writer combinations); `CLAUDE.md` "Where documents live" names `.shipwright/config/` as a hand-written exception.

## Acceptance Criteria
- [ ] AC1: A dry run in a repo with root files prints the plan (moves, drops, derived and retired skipped, imports, gates) and changes nothing; an already migrated repo reports `nothing_to_migrate`.
- [ ] AC2: `--apply` with every gate met moves tracked files with `git mv`, untracked by rename, writes and stages the stub last, never overwrites, drops identical duplicates, and is re-runnable after an interruption.
- [ ] AC3: A name that differs at both places, a symlink, or an incomplete migration refuses with exit 1 before anything moves; locks, `.tmp` files and the event log are untouched, and `test_results` is never migrated as content (its old copy is deleted).
- [ ] AC4: The ignore probe refuses a move into an ignored path and an unanswerable probe; each missing gate (flip version, plugin version, confirmation, active iterate or second worktree) refuses with the list.
- [ ] AC5: `--reverse` restores the root layout, refuses on an overwritten stub and on a plugin at or past the flip release without `--plugin-downgraded`.
- [ ] AC6: `@imports` are reported in the dry run and rewritten only with `--rewrite-imports`, line endings kept, both directions.
- [ ] AC7: The migration page and the CLAUDE.md wording exist; the `fixed_tmp` column is pinned against the writers.

## Spec Impact
NONE for behaviour: a new maintenance tool and a page; no hook, gate or reader changes, and the resolver rows are unchanged.

## Accepted limits
- No real run on this repo or a consumer before R3 (documented; the tool refuses without the gate flags).
- The per-repo gate is the operator's statement plus the two checks the tool can make (version, no active run or worktree); it cannot see a teammate's old plugin.
- `dev_server` moves with the rest; a running dev server's state file is moved as it stands (the server rewrites it on its next start).

- The `fixed_tmp` pin can only check that a non-test source names the file together with a `.tmp` sibling: the writers build temp names generically (`name + ".tmp"`).
- Not covered: a live write lock during the move (the page says to run outside a Claude Code session), the operator's global ignore file in the probe, `@imports` outside the root `CLAUDE.md` / `AGENTS.md`, and re-staging a stub left unstaged by an interrupted run (stage it by hand).

## Architecture Review
Question: should a gated, re-runnable mover with a rollback exist at all, and is dry run plus an operator statement the right guard? External: GPT approve, GLM approve (a move across repos against older plugins on other machines cannot be done safely without it). Internal: build it; add the order (stop writes, upgrade, migrate), re-run after merging branches cut before the move, and name the one irreversible step (the derived test results file). Reconciled: all three are on the migration page; the flip release became a constant of the tool (None until R3) so that "not run before R3" is enforced, not trusted.

## Out of Scope
The writer flip, the hard abort and stub creation by writers (R3); removing the fallbacks and the legacy lock (R4); the consumer repos (their cards are filed, R1e-4).
