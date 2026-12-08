# Writing & Maintaining Shipwright Plugins

> The meta-guide for changing Shipwright ITSELF (this monorepo): plugins,
> shared scripts, hooks, skills. Pointed to by `using-shipwright.md` and by the
> Stop reminder hook (`plugin_sync_reminder_on_stop.py`).
>
> Adapted from the obra/superpowers `writing-skills` meta-skill (MIT, © Jesse
> Vincent — https://github.com/obra/superpowers), retargeted to Shipwright's
> plugin-cache-drift problem.

## When this applies

You are editing framework files, not a target app, whenever a path is under
`plugins/*`, under `shared/*` (except `shared/tests/`), or named `SKILL.md`.
These are exactly the files `scripts/update-marketplace.sh` syncs into the
runtime cache at `~/.claude/plugins/cache/shipwright/`.

## The drift trap (why this guide exists)

Claude Code runs plugins from the **cache**, not your working tree. Edits to
`plugins/*` or `shared/*` land in the dev repo but the running session keeps
using the cached copy. Iterates 7–11 each shipped plugin-side fixes that
**silently never took effect** because the sync step was skipped. A new hook in
a `hooks.json` only fires in a *subsequent* session, after the cache is synced.

## Mandatory close-out (the hard gate)

After any plugin-side change, before you call it done:

1. **`git push`** — the marketplace clone tracks `origin/main`, so unpushed
   commits won't sync.
2. **`bash scripts/update-marketplace.sh`** — full file sync of `plugins/` +
   `shared/` into the installed cache (and cross-plugin symlinks).
3. **`uv run scripts/check_plugin_cache_sync.py --strict`** — per-file SHA-256
   drift check (CRLF-normalized) over the versioned plugin dirs AND the cached
   `shared/` tree, where the F11 verifier lives. Exit 1 on any drift. Must be
   green.
4. **Restart the Claude Code session** to load the synced plugins.

The Stop reminder hook surfaces this once per session. It files no triage item —
the plugin-cache re-sync is routine current-run maintenance, not a deferred
backlog item; act on the reminder, don't defer it.

**A second, separate sync target exists: the Codex plugin bundle.** If your
change touches `plugins/*/hooks/hooks.json`, any plugin's `scripts/`, or
`shared/` (the same paths this whole guide covers), also rebuild the Codex
bundle and re-verify it — it is a *generated* artifact with its own drift
gate, not something `update-marketplace.sh` (which only syncs Claude's
cache) touches:

```bash
uv run shared/scripts/tools/build_codex_plugin.py --project-root . --out dist/codex-plugin
uv run shared/scripts/tools/verify_codex_plugin_bundle.py --project-root . --bundle-dir dist/codex-plugin
```

See "Codex Plugin Bundle" in `docs/hooks-and-pipeline.md` for the full
build/merge/verify design.

## Conventions to honor

- **Read `docs/building-skills-plugins-agents.md` first** when you build or
  change a skill, hook or agent: it decides what goes in code and what goes to
  the AI. Anthropic's limits (description length, `SKILL.md` body size,
  reference depth) are in `shared/config/conventions.json`; `uv run
  shared/scripts/tools/check_skill_authoring.py --all` reports the skills that
  break one. A skill that passes it can still break the stricter size cap
  under "Size limits" below, which the anti-ratchet hook enforces.
- **Hooks** resolve paths via `${CLAUDE_PLUGIN_ROOT}` and reach shared scripts
  as `${CLAUDE_PLUGIN_ROOT}/../../shared/scripts/...`. Quote the placeholder.
  Python hooks run via `uv run --no-project`; shell hooks via `bash`.
  `--no-project` is mandatory (`test_hooks_uv_run_pinned.py` enforces it):
  without it, `uv run` resolves its target project from the session's CWD,
  not from the script's own path, so a session whose CWD happens to be an
  unrelated uv-managed project makes every hook try to sync/reinstall THAT
  project instead of running standalone (iterate-2026-09-28-hooks-uv-run-project-pin).
  `--no-project` also means a hook can no longer count on ambiently receiving
  a third-party dependency from the CWD project's pyproject.toml (this
  monorepo's own root pyproject.toml being the common case) — audit each
  script's own imports AND every `sys.executable`-propagated subprocess it
  spawns (a hook's fan-out chain shares the same interpreter as its parent),
  and add `--with <pkg>` explicitly for anything beyond the stdlib. If the
  same script is invoked from more than one plugin, the `--with` list must be
  identical everywhere (`test_hooks_uv_run_pinned.py`'s cross-plugin
  prefix-consistency check enforces it; `codex_hooks_sync.py`'s bundle merge
  hard-fails on a mismatch).
- **A hook registered in one plugin must usually be registered in all 12** so it
  fires regardless of which plugin is active. Hooks that emit context/blocks fire
  N times per event — make them **idempotent** (atomic O_EXCL session sentinel,
  set-merge marker, or `append_*_idempotent`). Mirror the meta-test in
  `shared/tests/` (forward: every plugin registers it; reverse: the script
  exists) — see `test_hook_registry_bloat.py` and `test_using_shipwright_hook.py`.
- **SessionStart output** uses `hookSpecificOutput.additionalContext`.
  **Stop output** uses top-level `{"decision":"block","reason":...}` (no wrapper)
  — pass-path is empty stdout. **Fail open**: a hook bug must never brick the
  agent; wrap `main()` and exit 0 on unexpected errors.
- **Update the docs you changed:** `docs/hooks-and-pipeline.md` when you touch any
  `hooks.json`, phase, validator, or startup-context read; `docs/guide.md` when a
  skill's command/flags/pipeline/constitution changes.
- **Size limits:** ≤300 LOC source/tests, ≤400 LOC runtime-prompts (SKILL.md,
  CLAUDE.md, plugin agents, shared prompts). The anti-ratchet pre-commit hook
  blocks growth past an existing baseline entry, and a file newly over the limit
  without one.
- **Tests live with the code:** plugin tests in `plugins/*/tests/`, shared-script
  and hook tests in `shared/tests/`. TDD: a failing test first, then the fix.

## Red flags — STOP

- "I edited the SKILL.md, it'll just work" — not until the cache is synced.
- "I'll register the hook in one plugin only" — it won't fire from the others.
- "The hook fires 12×, whatever" — duplicate context / double-blocks; dedupe it.
- "I'll skip the doc update" — `hooks-and-pipeline.md` is the SSoT; drift bites.
