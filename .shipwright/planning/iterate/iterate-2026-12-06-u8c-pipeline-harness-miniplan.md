# Mini-plan: u8c-pipeline-harness (intent pyramid U8c)

## Approach
1. SCN-02 harness: `shared/testkit/pipeline_scenario.py` drives the real orchestrator CLI (`single-session-next/apply`) with `minimal_valid_project.write_phase` as the canned phase-runner, enriched to one split, two requirements, one screen and a static app; the test phase serves the app on 127.0.0.1 and fetches it, the smoke result is what the fetch saw. Trace (phase, split, gate, artifacts, tasks, events) normalized and pinned by a committed golden JSON. Test in `integration-tests/`, marked `scenario("SCN-02")`.
2. SCN-09 harness: `shared/testkit/install_scratch.py` builds a scratch machine (clone with a space, empty HOME, PATH of wrappers around the system tools plus stand-ins for claude, uv, curl) and runs the real `install.sh` / `verify-setup.sh`. Test in `shared/tests/`, marked `scenario("SCN-09")`, one test per FR-01.23 AC.
3. Release suite: `shared/scripts/tools/run_release_suite.py` (every bound scenario in full, `uv run --offline`, secrets dropped, `gh` at a dead host, whole-suite deadline from `release_suite.budget_minutes`, process tree killed at the deadline) and `release_suite_gate.py` in the changelog plugin (gate in `release_prepare`, `--skip-release-suite REASON`, run-state record).
4. Config: SCN-02 and SCN-09 leave `unbound`, get measured minutes; `release_suite.budget_minutes: 30`; SCN-17 reason refreshed.
5. Docs: `docs/hooks-and-pipeline.md`, `docs/guide.md`; spec ACs; ADR drop; changelog drop.

## Alternative considered
- A gate that only warns when the suite is slower than 30 minutes: rejected, a slow suite then never gets fixed and a hang blocks the release anyway; a deadline that kills and names the slow scenario is the same cost for a green suite and honest for a slow one. The escape is explicit and recorded.
- Running the suite in a CI job instead of in `prepare`: rejected for U8c, the unit says `prepare`; CI already runs every test root.
- A real install on a VM or in a container: rejected, too heavy and not deterministic; a scratch machine with stand-ins runs in seconds and still runs the real scripts.
- Editing `minimal_valid_project.py` for the two-requirement product: rejected, the file is shared with U8b and the run plugin's tests; the harness enriches its output instead.

## Risks
- Windows: `bin/bash.exe` of Git for Windows puts the Git folders in front of the PATH, so the machine would not be bare (the real `curl` ran); the harness uses `usr/bin/bash.exe`. Linux/macOS use `bash` from the PATH.
- The suite starts `uv run --offline`: a cold uv cache fails a scenario with uv's own message on a new machine; documented, the maintainer's machine has the cache.
- Release golden traces: `release_prepare.py` changes, but the key `release-suite` appears only in projects with the suite config, so no golden trace moves; SKILL.md and references (frozen) are untouched.
