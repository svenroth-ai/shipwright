# Release suite gate (intent pyramid U8c)

## Decision
- Two deterministic harnesses: `shared/testkit/pipeline_scenario.py` (SCN-02: the real orchestrator CLI and phase gates with canned phase output, a two-requirement one-screen app served on loopback and fetched, golden trace `integration-tests/golden/scn02_simple_pipeline.trace.json`, 10 minute budget) and `shared/testkit/install_scratch.py` (SCN-09: the real `install.sh` and `verify-setup.sh` on a throw-away machine, stand-ins for claude, uv and curl).
- `shared/scripts/tools/run_release_suite.py` runs every bound scenario in full, one pytest process per test root, in id order.
- `release.py prepare` runs it as a gate (`release_suite_gate.py`) in a project that has `shared/config/scenario_selection.json`, after the version is chosen and before anything is written.
- **The 30 minute budget is a deadline, not a measurement.** At the deadline the process tree of what still runs is killed and the scenario is `timeout` (red). A scenario that never started is `not_run` (red, not blamed as slow). A suite that cannot run, gives an unusable answer, or says not applicable where the gate applies is `unavailable` (red). Bindings that disagree are `inconsistent` (red).
- The way past is `prepare --skip-release-suite "<reason>"`: nothing runs, a Notice is printed, status `skipped` and the reason are recorded in the run state (`release_suite`).
- SCN-10 stays bound to the audit group I tests (U8a). SCN-14 (unattended overnight run) and SCN-11 (Codex bundle, being removed) stay unbound with their reasons.

## Why
A warning (like the drift sweep) leaves a broken key scenario releasable and a slow suite unfixed. A deadline costs a green suite nothing and names the slow scenario. CI alone cannot be the gate: the release must not depend on GitHub or the network.

## Consequences and stated gaps
- A Shipwright release costs the suite time (measured in `measurement.md`). Consumer projects are unaffected: no config file, no command runs, `release_suite` is `null`.
- Offline is environment-built, not a sandbox: secrets, `SHIPWRIGHT_*`, `CLAUDE*` and the ssh agent dropped; empty git and gh config; `UV_OFFLINE`; HTTP traffic to a closed local port.
- Applicability is the config file: deleting it turns the gate off (chosen so that consumers are never gated).
- The suite tests the working tree; the answer and run state record `head` and `dirty`, a dirty tree is not refused.
- No slot from the F0 host pool is taken: on a busy host the deadline measures contention.
- The skip flag is open to an autonomous run; it is recorded, not blocked (judgement call for the operator).
- The agent shell tool may cut a long `prepare` before the deadline; a suite near its budget needs a background run.
- A green result is not reused by HEAD: if `prepare` runs twice the suite runs twice.
- **Known limit, not closed:** the concurrency check runs before the suite and again after it, but between that second look and the run-state save `upgrade_notes.check` (a subprocess) still runs and there is no lock, so a release that starts in that window can be overwritten. The existing guard is best effort by design (same checkout only, no lock); the suite only widened the first window, and the second look narrows it again. An override that meets a release during the suite is recorded like one found at the start.
- A scenario counts as green only when its tests ran in full: the suite runs pytest with the ini mark filters switched off (`-m ""`, so `-m "not slow"` of the repo does not hide a bound test) and a summary with skipped, deselected, xfailed or xpassed tests is red. The budget must be finite, positive and at most 1440 minutes, in the tool and in the gate; any other value falls back to 30 (config) or is refused (command line).
- The SCN-02 golden is a second golden next to the driven pipeline test; regenerate with `uv run shared/testkit/pipeline_scenario.py <path>`.

## Rejected
Warn only; CI only; a real install in a VM or container; editing `minimal_valid_project.py` (shared with U8b); reusing a green suite by HEAD.
