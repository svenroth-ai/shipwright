# Iterate Spec: stale-plugin-mirrors

- **Run ID:** iterate-2026-12-30-stale-plugin-mirrors
- **Type:** bug
- **Complexity:** medium
- **Status:** draft

## Goal
After a plugin update, the session-start cache repair brings `plugins/` and `shared/` to the installed release, so
code in one never imports code of another version from the other (issue #1364).

## Root cause
The repair treats a tree as healthy when no file is *missing*. It never re-points a symlinked plugin mirror, never
overlays a copied mirror whose files all exist, and never refreshes `shared/` unless the clone has a new file.

## Acceptance Criteria
- [ ] A symlinked mirror pointing at an older (or removed) installed version of the same plugin is re-pointed at the
      newest installed version, atomically. No file is written through a link.
- [ ] A symlink pointing anywhere else is left alone and the cache is not reported ready.
- [ ] A copied mirror whose plugin manifest differs from the newest installed version's is overlaid; the manifest is
      written last, so an interrupted overlay is retried.
- [ ] `shared/` is overlaid from the marketplace clone when the clone's release equals the newest installed release and
      `shared/` was not yet refreshed for that release.
- [ ] A clone that is ahead of or behind the installed plugins does not overwrite any file of `shared/`; files `shared/` is missing are added from it. One exception, by design: a copy this hook started and did
      not finish (stamp `copying`) is completed from the clone whatever its release, overwriting, because two halves of
      two releases are worse than one release.
- [ ] The `--plugin-dir` developer layout is untouched.

## Spec Impact
- **Classification:** modify
- **MODIFY:** FR-01.24 (new AC171)

## Out of Scope
- Removing files an older version left behind in a copied tree (overlay only, as today).
- Content comparison of every file (stale-content detection stays with `check_plugin_cache_sync.py`).

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| Claude Code plugin install | cache repair | `.claude-plugin/plugin.json` version |
| cache repair | cache repair (next session) | release stamp file beside `shared/` |

## Confidence Calibration
- **Boundaries touched:** see above
- **Empirical probes run:** `_heal_plugins` over a stale copied mirror returned ready and kept the old file; a clone
  with changed contents only is not copied over `shared/`.
- **Test Completeness Ledger:** recorded at F5
- **Confidence-pattern check:** pending

## Refresh rules (settled after review)
Release = `version` in a tree's `.claude-plugin/plugin.json`. The newest installed directory per plugin is chosen by
directory name as before; its release is read from the manifest (on developer caches the directory name differs).
The release `shared/` follows is the highest release among installed plugins.

| `shared/` state | Action | Ready |
|---|---|---|
| sentinel missing | restore from any clone | as today |
| stamp reads `copying` (unfinished copy) | complete it from the clone, any release | if it succeeds |
| clone release = installed release, stamp differs or files missing | drop stamp, overlay, write stamp last | if it succeeds |
| both releases known and different | add missing files, overwrite none, one stderr line | if the file set is whole afterwards |
| a release unknown | today's presence check only | as today |

- Copied mirror: stale when the source release is known and the mirror manifest is missing or differs. Every mirror
  copy (absent, short, stale) removes the mirror manifest first and writes it last.
- Symlinked mirror: re-pointed only when its resolved target is `cache/<name>/<same plugin>/<one segment>` and the
  newest directory has a manifest.
- A mirror or `shared/` that is, or contains, a link or junction is never written: judged by its file set, named
  on stderr. Not ready would switch every session hook off with nothing able to repair it.
- `run_if_cache_ready.py` uses the same read-only "current?" check.
- If the helper cannot be imported, the repair is skipped with a warning and the cache is not ready (as for the
  lock helper).

**Known limits:** equal release does not prove equal code (unreleased commits on the clone); a higher stray version
directory wins over the installed one; files an older release left behind stay; an older plugin's hook copy may run
the old rules until all plugins are updated.

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** high
- **Summary:** approach right; rules for a mismatched clone, readiness, the fallback hook and write order were missing.
- **Findings:** clone-ahead overlay (high, fix), readiness on mismatch (high, fix), `run_if_cache_ready.py` missing
  (high, fix), manifest-last for every copy (high, fix), stamp invalidation (medium, fix), release from manifest
  (medium, fix), junction (medium, fix), link ownership (medium, fix), missing manifest (medium, fix), test fixtures
  copy helpers by name (medium, fix), highest-directory rule (medium, disclose), equal release (medium, disclose),
  first-refresh duration (medium, fix: measure), docs (low, fix).
- **Known limitations:** see above
- **Status:** 12 fixed, 2 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** build option A.
- **Findings:** missing-file rule defeats the mismatch criterion (medium, fix), mismatch behaviour unspecified
  (medium, fix), equal release (low, disclose), stamp cases (low, fix), sync script writes `shared/` without stamp
  (low, disclose: one extra overlay), link safety (low, fix).
- **Known limitations:** see above
- **Status:** 4 fixed, 2 disclosed

## External Plan Review
glm revise, openai revise. Integrated: stamp written last and dropped before any copy, version ordering tested,
link and junction rules, readiness on failure, a missing helper is not ready.

## Architecture Review
glm approve, openai approve: option A. No changes.

## Code review dispositions
- **Fixed:** unfinished `shared/` copy certified as current; junction switching all hooks off; cloud folders read as
  junctions; files half written while other sessions read them; writing through links nested in a mirror; temporary
  link left after a failed re-point; missing tests and docs.
- **Changed rule (external: junction "not ready"):** a junction is judged by its file set and never written.
- **Disclosed:** files removed by a release stay; a file/directory type change between releases needs a manual cache
  reset; re-pointing links works on POSIX only; after a partial update an older hook copy may win one session.
- **Not a defect:** vendored copies "missing" from the reviewed diff (left out on purpose, drift test covers them);
  fallback restore from a differently named clone (that path has no same-name clone and is never reported ready).

**PR review on #1366:** with a clone on another release a short `shared/` was reported ready and never topped up (the previous hook did top it up). Fixed: missing files are added, existing ones are left alone.
