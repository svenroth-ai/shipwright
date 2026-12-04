# Migration — root files into `.shipwright/config/` (`root-files-into-config`)

**Applies to:** every project that uses Shipwright plugins.
**Introduced by:** the `root-files-into-config` campaign, step R2 (the tool). The writers flipped in release 0.38.0 (R3).
**Do you have to do anything?** Yes, once you install 0.38.0 or later. A project that still keeps these files at the root
stops with `root_after_flip` and a pointer to this page until it is migrated (or you go back to the previous plugin version).
The tool runs for real with `--flip-version 0.38.0`; the dry run always works. Read "Before you move" first.

## What changes

The `shipwright_*` files at the repo root (run config and the other phase configs, the baselines, the AC registry,
the accepted-risks list, `audit_config.json`) move to `.shipwright/config/`; `shipwright_dev_server.json` moves to
`.shipwright/runtime/`. The event log `shipwright_events.jsonl` stays at the root. The root run config
`shipwright_run_config.json` stays as a short **pointer stub** (first line `SHIPWRIGHT-POINTER/1`), so an older plugin
that still looks for it fails with a clear message instead of treating the project as new. Do not edit or delete the stub.
`shipwright_test_results.json` is derived and is not moved: the tool deletes the old copy (so no second copy can appear) and the next run writes it at the new place.

The release that flips the writers is **0.38.0** (`--flip-version 0.38.0`).

## Before you move

All of these must hold; the tool checks what it can and refuses otherwise (`refused_gate` lists what is missing):

1. The release that flips the writers is installed (`--flip-version X.Y.Z` names it; the `shipwright-run` plugin, read from the checkout the tool sits in or the newest cached copy, must be at or past it; a pre-release does not count).
2. Nobody on the team, no CI job and no WebUI instance still runs a plugin from before the dual-read release
   (the tool cannot see their machines: you state it with `--gate-confirmed`) and writes to the repo are stopped, a running dev server included (it would recreate its state file at the old place).
3. No iterate run is active and no second worktree is open.
4. `.gitignore` does not hide the new paths (the tool asks git; the canonical block and the self-heal re-include
   `.shipwright/config/`).

## Order

Stop writes (CI, WebUI, teammates, any dev server), update the plugins, run the tool **outside a Claude Code session in
that repo** (its hooks could write a root file mid-move), commit, resume. After you merge any branch cut before the
move, run the tool again: it is re-runnable, drops identical copies and refuses different ones. Merge or remove open
worktrees first (the tool lists the blocker; `git worktree prune` only for stale ones). Run a test run afterwards, since
the old `shipwright_test_results.json` is deleted and is regenerated at the new place.

## Moving

```bash
uv run <shipwright>/shared/scripts/tools/migrate_root_files.py --project-root .            # dry run: plan, imports, gates
uv run <shipwright>/shared/scripts/tools/migrate_root_files.py --project-root . --apply \
    --flip-version X.Y.Z --gate-confirmed [--rewrite-imports]
git commit -m "chore: move the Shipwright root files into .shipwright/config/"
```

Tracked files move with `git mv`, untracked ones are renamed and staged (an untracked file your `.gitignore` hides at the root is moved but **not** staged, and listed as `kept_unstaged`: add an ignore line for its new path yourself, or a later `git add -A` publishes it); nothing is ever overwritten; locks, `.tmp` files and the
event log are not touched; the run config moves after every other file and the stub is created last (never over an existing file) and staged; a file or stub that cannot be staged is an error (exit 2), because the commit would record the root marker as deleted. The dev-server state under `.shipwright/runtime/` is never staged (runtime state is not committed). A name present at both
places with different content stops the tool before anything moves (keep the one you want, delete the other, re-run);
a byte-identical twin is simply dropped (unless the tracked twin has uncommitted changes: `refused_uncommitted_change`, commit or restore it first). `@shipwright_*` imports in `CLAUDE.md` / `AGENTS.md` are listed by the dry run
and rewritten (and staged) only with `--rewrite-imports`; without it they keep pointing at the stub, so Claude Code no longer loads
that state until you rewrite them.

## One file needs a manual carry-over

Git does not follow the run config to its new place: the root path stays occupied by the stub, so a branch that edited
`shipwright_run_config.json` conflicts with the stub, and its edits do not reach `.shipwright/config/`. Merge or
rebase every open branch before the move, or copy such an edit by hand afterwards. The stub commit also needs the line
`shipwright_run_config.json text eol=lf` in `.gitattributes` (R3 adds it for this repo).

## Recovery

* **Interrupted move:** run the tool again; it works per file and continues. A stub at the root with no
  `.shipwright/config/shipwright_run_config.json` is an incomplete migration (`refused_incomplete_migration`): restore the
  file from git history or a backup, then run again.
* **Roll back, simplest:** if the migration commit is the last change, `git revert` it (the tool only changes the working tree and the index). Otherwise
  downgrade the plugins to the release before the flip, then
  `migrate_root_files.py --reverse --flip-version X.Y.Z --plugin-downgraded --apply` (also `--gate-confirmed`; add `--rewrite-imports` to restore the
  imports; the reverse moves every file back and removes the stub just before the run config). Run it from a checkout of the flip release (or later), with the installed plugins downgraded; the version it checks is that of its own checkout or newest cached copy, so `--plugin-downgraded` states the rest. Without the downgrade the tool refuses: a post-flip plugin aborts on a real root run config.
* **Not reversible by `--reverse`:** the deleted old `shipwright_test_results.json` (regenerated by the next run) and any
  file that exists only at the new place is moved to the root as well. Pass `--rewrite-imports` in both directions, or the
  imports keep the other layout.
* **Stub overwritten** (`refused_stub_overwritten`): keep the root file for inspection; the copy under
  `.shipwright/config/` is the source of truth. Put the stub back (`git show <migration commit>:shipwright_run_config.json`),
  then reverse.

## Supported combinations

The plugin cache holds ONE shared tree that every installed plugin version uses, so the layout the code follows is set by the newest synced release, not by one plugin's own version. To go back to the previous release, sync the previous release's plugins and shared tree (`scripts/update-marketplace.sh` from that release, then `scripts/check_plugin_cache_sync.py --strict`); a project already migrated can be moved back with `migrate_root_files.py --reverse`.

| Plugins | Project layout | Result |
|---|---|---|
| dual-read release up to the release before 0.38.0 | root files or migrated | works |
| 0.38.0 or newer | migrated | works |
| 0.38.0 or newer | root files | stops with `root_after_flip` until the project is migrated |
| before the dual-read release | root files | works |
| before the dual-read release | migrated (stub at the root) | the run config is refused with the stub text, but some older readers (baseline checks, a few verifiers) skip silently and an older writer recreates a root file: never keep such plugins in use after the move |

Only the root `CLAUDE.md` and `AGENTS.md` are scanned for `@` imports (a file that is not plain UTF-8 is reported as skipped); check `CLAUDE.local.md`, nested `CLAUDE.md` files and `.claude/` rules by hand. The ignore probe uses the repo's own ignore files, not your global ignore file.

Remove this page, the tool and its fallbacks in R4, once the supported-version policy is met.
