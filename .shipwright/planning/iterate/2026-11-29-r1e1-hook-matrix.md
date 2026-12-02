# Iterate Spec: r1e1-hook-matrix

- **Run ID:** iterate-2026-11-29-r1e1-hook-matrix
- **Type:** change
- **Complexity:** medium. A new shared library and CLI tool that execute every registered hook, the R3 blocker test of the root-files campaign, and the existing schema test moved onto the shared discovery.
- **Status:** implemented

## Goal
This is the first R1e PR of the root-files campaign (BRIEF `.shipwright/planning/campaigns/2026-11-14-root-files-into-shipwright-dir-BRIEF.md`, item 14.6; result recorded as item 16). R3 leaves a text stub at the root `shipwright_run_config.json` and moves the real configs into `.shipwright/config/`. Every hook, new or from an older plugin, must survive that state. It must never block the session, never rewrite or delete the stub, and never write a moved config back to its root name (two copies make every later reader raise `LayoutError`). 14.6 turns this into one automated check instead of a hand-written list of exit codes. The check runs at HEAD and at the minimum-supported plugin version, and it is a BLOCKER for creating any stub in R3.

**R1e split (this run, BRIEF 16):**
- R1e-1: the hook matrix (this PR).
- R1e-2: `LayoutError` handling per module.
- R1e-3: `rel_at(commit=None)`, the pre-commit `--staged` index read, the literal guard, and the anti-ratchet traceback.
- R1e-4: the WebUI and leadwright cards.

## Spike (before planning)
Every registered hook ran against a fixture with the root stub and the run config at its new place, using the hooks of HEAD, `v0.37.0` and the pre-campaign probe baseline `be981a42b`. In all three:
- no hook exited 2;
- the stub stayed byte-identical;
- no moved file reappeared at the root.

The Stop handoff writer creates the root `shipwright_run_config.json.lock`. That is expected: it is the dual-lock window (4.7.2). The SessionStart chain went over 30 s because `import_github_findings` waits about 40 s on GitHub. Logged out of GitHub, it takes 8 s.

## Design
1. **`shared/scripts/lib/hook_matrix.py`** finds and runs the hooks.
   - **`enumerate_hooks(plugins_root)`** reads every `plugins/*/hooks/hooks.json` and `plugins/*/hooks-codex/hooks.json`. It returns every command hook as `HookCase(plugin, event, matcher, command, runtime)`, for every event, with no filter. A manifest entry it cannot parse (no hooks list, an entry that is not an object or has no type, a non-string matcher, an empty command) raises `HookManifestError`; it is never skipped. A command that cannot be split is a launch failure.
   - **`per_tool`** makes one case per tool a matcher names (`Write|Bash` runs both), plus, for each write tool, a second case that edits a moved config at its new place.
   - **`distinct`** keeps one case per (runtime, event, tool, edit target, command text, sha256 of every file the command names and its sibling modules). The probe does not collapse. The representative plugin is chosen in `PLUGIN_TO_PHASE` order, so a phase-aware hook never lands on a plugin it ignores.
   - **`stdin_for`** builds the event-shaped input for the case's tool:
     - Bash or PowerShell: a harmless `echo ok`;
     - Agent or Task: a subagent call;
     - Skill: a skill name;
     - otherwise: an Edit of `src/app.py` or of the moved config.
     - SubagentStop gets the agent type.
   - **`run_hook`** runs the hook:
     - GitHub logged out (empty `GH_CONFIG_DIR`, the token variables removed);
     - every caller `GIT_*`, `SHIPWRIGHT_*` and `CLAUDE_*` variable removed, so the hook resolves its project from its cwd as it will in R3 (no pinned project root); `CLAUDE_PLUGIN_ROOT` and `CLAUDE_PROJECT_DIR` set as Claude Code sets them;
     - its own process group, with the whole tree killed on a timeout (120 s).
     - A launch failure is reported as such, never as a hook result.
2. **`shared/scripts/lib/hook_matrix_fixture.py`** builds the fixtures and applies the rules.
   - **Two committed git fixtures,** built once per test module and copied per case:
     - `legacy`: every moving file at its root name;
     - `migrated`: the full R3 state from this tree's resolver. It has the stub from `shipwright_pointer.render`, every moving file at its new place (except the runtime dev-server state), and the event log at the root. `.gitattributes` sets `eol=lf` for the stub.
   - **`check_case`** reports these violations:
     - **a block that only happens after the move:** an exit 2, a JSON `decision: block`, a `permissionDecision: deny` or a `continue: false` (one JSON document or one per line), rerun in the legacy layout and counted only if that run does not block at all; a control run that cannot finish (twice) makes the case unjudged (infra), never clean;
     - **the stub:** rewritten or deleted;
     - **a second copy:** a moved file's root name appears;
     - **a damaged moved file:** a moved file is deleted, no longer parses (JSON and YAML), or holds a stub;
     - **temp residue:** a fixed-name temp file is left at the root;
     - **an unknown `shipwright_*` root file** appears;
     - **a `LayoutError`:** its class name or one of its codes (from `shipwright_layout._FIX`) shows up in stdout, stderr or any file the hook wrote;
     - **a failure that only happens after the move:** an uncaught traceback or an exit other than 0 and 2 that the legacy control does not show, or shows as a different failure (exception type or exit code). At HEAD any traceback is a violation; for an old version a traceback that the legacy layout shows too is only a note;
     - **the git index or HEAD changed** (a hook that stages or commits);
     - **a timeout,** retried once on a fresh copy.
   - The registry's data-file locks are allowed at the root.
3. **`shared/scripts/tools/hook_matrix_probe.py --ref <commit-ish> [--repo] [--jobs]`** runs the matrix with the hooks of another commit.
   - It extracts with `git archive` into the cache shape: the plugin roots from `--ref`, `shared/` from `--shared-ref` (default `--ref`) and the plugin mirror that shared code reaches through `<shared>/../plugins` from `--mirror-ref` (default `--shared-ref`). An installed plugin version has no `shared/` of its own: every cached version runs with the cache's one shared tree and one mirror, copied from whichever release synced last, so R3 must probe every combination a consumer can load. The report's `scope` is `idle` until R1e-2 adds the stateful scenarios. No worktree is registered. The read-only git objects are removed with a chmod retry.
   - It runs every entry, uncollapsed (one case per tool), against this tree's fixtures.
   - It prints a JSON report. Exit codes:
     - 0: clean;
     - 1: harm;
     - 2: the probe could not judge (bad ref, no hooks, an unreadable manifest, a hook that could not start, any unexpected error). Never 0 in that case.
   - This is the "minimum-supported tag" half of 14.6. R3's cutover gate runs it for every plugin version a consumer loads (14.8).
4. **Tests.**
   - `shared/tests/test_hook_matrix_migrated_layout.py`:
     - every distinct hook at HEAD;
     - a non-vacuity canary: the SessionStart chain still injects its guidance in the migrated fixture;
     - discovery equals an independent manifest walk (Codex included);
     - the representative order is pinned to `PLUGIN_TO_PHASE`.
   - `shared/tests/test_hook_matrix_rules.py`: every rule shown on a fake hook, both ways.
   - `shared/tests/test_hook_matrix_probe.py`:
     - the probe on a throw-away repo (clean commit, harmful commit, bad ref, no hooks, no temp or worktree left behind);
     - strict manifests;
     - collapsing;
     - matcher-shaped stdin.
5. **The schema test moves onto the shared discovery.** It runs the distinct Claude cases in the committed legacy fixture, logged out of GitHub. Before it ran 110 entries with live GitHub calls; now it runs 35, and the file shrinks from 417 to 288 lines.
6. **Docs.** `docs/hooks-and-pipeline.md` ("Tests that run every hook") and BRIEF item 16.

## Acceptance Criteria
- [x] AC1: Every distinct registered hook (Claude and Codex) does no harm in the migrated fixture at HEAD:
  - no block that the legacy layout does not also show;
  - the stub is untouched;
  - no second copy, no damaged moved file, no temp residue;
  - no `LayoutError`, no uncaught traceback, no timeout.
  - The canary shows that the hooks treat the fixture as a Shipwright project.
- [x] AC2: Each rule fires on a fake hook that commits that harm. A root lock, and a block that also happens in the legacy layout, pass. An old version's traceback is only a note. A hook that cannot start is an infra finding.
- [x] AC3: `hook_matrix_probe.py --ref` runs that commit's hooks against this tree's fixtures.
  - It exits 0 when clean and 1 on harm.
  - It exits 2, never 0, for a bad ref or a tree with no hooks.
  - It registers no worktree and leaves no temp tree.
  - `--shared-ref` and `--mirror-ref` combine one ref's plugins with other refs' `shared/` and plugin mirror.
  - Measured clean: `v0.37.0` (206 cases), `be981a42b` (204 cases), and three mixed combinations of `v0.37.0` with HEAD.
- [x] AC4: The schema test and the matrix discover hooks through one function. Discovery loses no entry (checked against an independent walk), and a malformed manifest is an error.

## Spec Impact
NONE. No hook, resolver or reader changes. This PR adds tests, a diagnostic tool and the test library.

## Plan Review (internal, opus-plan-reviewer: revise)
Every high and medium finding was taken into the design above:
- the full R3 fixture as a committed git repo;
- block/deny as a block class, judged differentially against the legacy layout;
- `LayoutError` detected by its codes and in written files;
- the rule for a damaged moved file, temp residue and tracebacks;
- matcher-shaped stdin;
- Codex manifests included;
- the canary;
- `git archive` instead of a worktree;
- the probe uncollapsed;
- the collapsing key made code-aware with a phase-map representative;
- the schema test moved onto the distinct cases, so F0 runs fewer hooks than before (about 72 instead of 110);
- network off, and the process tree killed.

A finding that was handled differently than suggested: "an opt-in test of the probe against real old hooks" became the recorded measurement (AC3) plus the R3 precondition in BRIEF 16, because an env-gated test would be a silent skip.

## Architecture Review
- **Internal (architecture-internal-reviewer): approve, with three conditions.** All three are met:
  - collapsing is content- and phase-aware, and the probe does not collapse;
  - discovery returns every event, and the schema test filters afterwards;
  - the timeout and network policy is set: logged out, 120 s, one retry, the tree killed.
- **External:** GLM and GPT both said revise, with no contradiction.
  - Both raised cost and proportionality. Answered with measurements: the matrix takes about 40 s on six workers, and net F0 hook runs go down.
  - GPT asked that the `--ref` tool not become a lasting interface. Answered: the probe retires with the stub (BRIEF 4.6, stated in its docstring).

## External Plan Review
GLM approved, GPT asked for revision, with no contradiction. The findings were the same as the internal ones and are handled above:
- collapsing by plugin root;
- a fresh fixture per case;
- the timeout policy;
- strict parsing of old manifests;
- cleanup when interrupted;
- direct coverage of discovery;
- "never clean when it could not judge" (empty discovery, a launch failure);
- matcher-specific paths;
- killing the process tree;
- trusted refs only (stated in the tool's docstring).

## Review Fixes (spec-reviewer fail, external code review GPT revise / GLM approve)
- Strict manifest shapes and non-string matchers raise; an unsplittable command is an infra finding (probe exit 2, not a traceback).
- The block comparison asks whether the control blocked at all (a hook switching exit 2 for a JSON deny is not harm); pretty-printed JSON is read; a control run that cannot finish is retried once, then infra.
- YAML moved files are parse-checked; pipes are drained with a bound after the tree kill; `tarfile` without `data_filter` (an old 3.11 patch) still extracts.
- BRIEF 16 says the R3 precondition is binding and built in R3, not already machine-checked.
- Not taken: Windows job objects (the bounded drain covers the hang; a job object is platform code the probe does not need for no-harm judgement).

## Code Review (code-reviewer: approve) and Doubt Review (doubt-reviewer: broken)
Taken:
- `continue: false` counts as a block.
- The probe pairs plugins and `shared/` from separate refs (`--shared-ref`); R3 must probe every pairing (doubt high 1).
- A crash or a non-0/2 exit that only the migrated layout causes is harm for an old version too, judged against the legacy control (doubt high 2).
- Every tool of a matcher runs, and write tools also edit a moved config (doubt medium, code low).
- No pinned `SHIPWRIGHT_PROJECT_ROOT`: all caller `GIT_*`, `SHIPWRIGHT_*`, `CLAUDE_*` variables are removed, so the hooks take production's root resolution (doubt medium).
- The collapse key hashes the named script's sibling modules (doubt and code low).
- The git index and HEAD are part of the snapshot (doubt low).
- SubagentStop gets the matcher's tool; any unexpected probe error is exit 2; the fixture commits with gpg signing off; temp residue is reported once; the retry test checks the second copy.

Round 3 (external code review GPT + GLM revise; doubt re-check: holds):
- The collapse key now includes the edit target: the moved-config edits had been collapsed away at HEAD (both external reviewers, high).
- Failures in both layouts are compared by exception type or exit code; a different failure is harm (GPT high, doubt low).
- The probe builds the cache shape with a third tree, the plugin mirror (`--mirror-ref`) (doubt medium).
- `LayoutError` codes match at word boundaries in every changed file (no size cut); YAML is always parse-checked (PyYAML is a dependency); SubagentStop without a matcher gets a default agent type.
- BRIEF 16's binding R3 paragraph now names the stateful-scenario dependency and the probe report carries `scope: idle` (doubt medium); the harm list is current; Codex coverage is stated as the Claude-runtime branch (doubt low).
- Not taken: Windows job objects (GPT medium, again); a grandchild that outlives the launcher and the tree kill is reported as a timeout, never as clean.

Not taken in this PR, recorded as an R3 precondition in BRIEF 16 (doubt high 3): the hooks run on an idle project (no active iterate, linked worktree, armed gate or review transcript), so the stateful writers' paths (iterate stop-finalize, worktree-gate arming and deny, review-payload writers) are not exercised. R1e-2, which reviews every reader and writer per module, adds these as matrix scenarios before R3. Writes outside the fixture (plugin tree, home directory) stay outside the snapshot; no current hook was found writing there.

## Out of Scope
- R1e-2, R1e-3 and R1e-4 (see the split above). Any fix a future violation would need; the matrix finds none today.
- Running the old-version matrix on every PR (architecture brief, alternative 2).
- Whether a feature still works in the new layout. The matrix proves no harm; R1e-2 reviews the readers.
