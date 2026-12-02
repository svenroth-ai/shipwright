# F0 in WSL for our own repositories (maintainer tool)

- Run: `iterate-2026-12-02-f0-wsl-executor`
- Intent: feature (maintainer tooling), Complexity: small-medium, Spec impact: NONE (nothing under `shared/`, `plugins/`, CI or shipped config changes)
- Brief: `.shipwright/planning/iterate/iterate-f0-wsl-executor-windows-parity-BRIEF.md` (operator-approved, unversioned in the main checkout)

## Decision

Add `scripts/f0_wsl.py` (+ `scripts/f0_wsl_slot.py`, its WSL-side slot wrapper) and a maintainer note in `docs/guide.md`. Only the F0 *test step* moves to WSL; daily work, hooks, git and every later phase stay native on Windows. No product behaviour changes.

## Clarifications settled before building

1. **Is top-level `scripts/` shipped?** No. `.claude-plugin/marketplace.json` lists every plugin with `source: ./plugins/<name>`; `scripts/update-marketplace.sh` syncs each plugin directory plus `shared/` into `~/.claude/plugins/cache/shipwright/` and nothing else. The tool therefore sits at the only place that is never delivered. Nothing in `shared/` or `plugins/` imports it.
2. **Artefacts and acceptance.** F0 (`run_test_suite.py`) writes per-unit JUnit/coverage into run-scoped temp dirs and retains the reports plus a side-manifest under `<MAIN repo root>/.shipwright/runs/f0-evidence/published/<run>/` (`suite_retention.retention_root`, resolved to the main root of whatever checkout it ran in). The tool runs F0 in a detached worktree of a Linux mirror, so the "main root" is the mirror; the tool copies `.shipwright/runs/f0-evidence/` to the Windows main root with `cp -a` from inside WSL and rewrites the Linux absolute prefixes in the copied JSON manifests. Because the certified commit is the exact Windows `HEAD`, F5c staging (`stage_f0_evidence.py`) and the F11 verifiers see matching provenance. See "Evidence acceptance" below for what was verified.
3. **Five failures that occur only in WSL** (1 leadwright, 4 webui) — root causes found, none skipped silently:
   - **webui, 4 tests** (`grade-runner`, `codex-oracle-runner`, `reminder-cli-runner`, `triage-cli-runner`): they assert the spawned binary is the bare string `uv`. `resolveUv()` mocks the version probe but still calls `resolvePosixBin("uv", env)`, which stats the *real* filesystem and returns an absolute path whenever a real `uv` is on PATH or in `~/.local/bin`. Native Windows returns `"uv"` by platform; WSL has uv installed, so the tests fail. Verified: all four pass (38/38) when no real uv is reachable (empty `HOME`, PATH without `~/.local/bin`). **Fix belongs in `shipwright-webui`** (make the tests hermetic: inject `platform: "win32"` or a `baseEnv`/`homeDir` with no uv). Not changed here: it is another repository with its own PR flow, and the brief forbids silent skipping, so it is listed in the final report as an open item.
   - **leadwright, 1 test** (`extraction-wiring … leadwright.json is unreadable (fail closed)`): passes alone (4/4 runs), fails in the whole suite when the slot is small (weight 4 of 24 CPUs; vitest starts one worker per CPU inside a 4-CPU scope; the test waits on a 10 s watcher event). Green with weight 8. The tool's default slot weight is therefore 8. The repo already notes the same test timing out once on a loaded runner (PR #170). No timeout was raised.
4. **Two tool-level findings during the first full run** (both fixed in the tool, not in the product):
   - `plugins/shipwright-adopt` component inventory skips any path containing a `.cache` component; the operator's `TMPDIR=~/.cache/tmp` put pytest temp dirs there → 18 adopt failures. The tool now exports its own disk-backed `TMPDIR=$HOME/f0-tmp` (no dot component) for the run.
   - `shared/tests/test_shipwright_paths_guard.py` forbids naming a root config file as a literal in Python; the tool detects "suite repo" by the presence of `run_test_suite.py` instead.

## Acceptance (from the brief)

- Preflight failure → one line, exit 75 ("run natively"), nothing written to the Windows tree.
- Uncommitted tracked change → refused with the file list, exit 76.
- Two repos at once go through the one WSL pool.
- shipwright broad F0 green with evidence accepted downstream; webui and leadwright one F0 each, results back.

## Evidence acceptance and measurements

Filled in at finalization (see the iterate summary / ADR drop).
