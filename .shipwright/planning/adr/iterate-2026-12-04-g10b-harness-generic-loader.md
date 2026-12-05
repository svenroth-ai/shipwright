# The run harness finds its plugin through the conversion definition; `dry` and the operator procedure

Campaign dfp-generator, unit G10b. Complexity medium. New acceptance criterion FR-01.11 AC101.

## Decision

`shared/testkit/fullrun_definition.py` reads a plugin's conversion definition (version 2: `plugin`, `plugin_root`, `skill_path`, the one `test_roots` entry inside the plugin, the scenario ids) and finds the scenario modules by the golden-root convention of the changelog pilot: `<tests_root>/golden/` is a package, each `scenarios_*.py` holds a `SCENARIOS` dict. It replaces the module tuple, the plugin path and the skill path that were written into the harness. `list` and `build` take `--plugin` (default `shipwright-changelog`) and `--definition`; `run.json` records the definition, so `collect` and `dry` need no flags (a `run.json` from before this unit is read as the changelog). The changelog has no definition file of its own, so a built-in one stands in for exactly that plugin; any other plugin without a definition is refused. `fullrun_dry.py` ports `cmd_dry`: the golden root's replay driver runs the release flow over the built scratch under the environment `env.sh` gives a model run, and `collect` compares the result with the committed replay trace. `docs/harness-model-runs.md` is the operator procedure (build, spawn the Opus subagent, `final.txt`, collect, report, what is judged, where run folders live, `launch` stays disabled).

## Behaviour proof

`shared/tests/test_fullrun_dry.py` builds real scenarios through the command line, runs `dry` and `collect`, and asserts the collected trace equals the committed replay trace step by step (names, exit codes and the whole trace): 22 changelog scenarios, 26 cases with the two layouts. A second test checks that the equal list and the by-design table together name every one of the 47 scenarios of the golden root. The generic loading has its own test file (definition parsing and refusals, discovery, duplicate and absent scenario ids, the early refusal of a golden root that lacks the changelog's helper modules, the pilot found in the real repository, a run.json without a definition). The G10a equality tests are unchanged and pass.

## Deliberate differences from the original `dry`

1. A run built at a single step (18 scenarios) is refused; the original replayed a whole release flow it had not been built for. The shell that sources `env.sh` starts from the scratch's own allowlisted environment, not the caller's.
2. The module list is discovered, so `list` prints the modules in alphabetical order, not the original's order.
3. Plugin root and skill path come from the definition instead of fixed strings (same values for the changelog).
4. Found by running the dry test on Linux (WSL), where a PATH folder that holds a real gh is dropped from the scratch environment and `uv` can live in it: `build` now adds a one-line `uv` wrapper folder at the END of the PATH when `uv` is no longer reachable (`fullrun_env.keep_uv`, POSIX only, no real gh exposed); the uv warm-up resolves the three more environments the replayed flow needs offline (the tree's root project, the evidence audit, the compliance project), as the golden conftest's probes do; `dry` drops the model shim folder from the PATH it runs under, because a bare gh on a POSIX PATH is the logged-in shim a model may call, and the replay driver reaches gh through the seam only (a bare logged-in gh would add calls the replay never makes). On Windows none of this changes a result.

## Stated limits

- Capture, the prompts, the command classification and the evidence still follow the changelog's golden root and release flow (`golden.scenario_core`, `driver_replay`, `scenario_support`, the modules `scenarios_release` and `scenarios_modes`). The loader refuses, in plain words, a plugin whose golden root lacks them. The generic part is the loading; making the rest plugin-neutral waits for a second plugin that needs it.
- Scenarios the golden modules define but the definition does not list are not an error (the definition may name a subset); ids the definition names but no module defines are.
- The loader and `dry` execute Python from the exported tree; definitions and trees are trusted input (the procedure page says so).
- The dry test builds for real, so it needs the online `uv` resolve of the build once per test and about 80 seconds in total; CI has the network the offline-proof test already uses.
- `dry` needs bash (Git Bash on Windows).

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| (openai, high) the replay test depends on a `uv` warm-up the plan leaves implicit | rejected-with-reason: the build does the warm-up itself (`warm_uv`), the same step the G10a wiring test replaces and `test_release_offline_proof` already needs; stated as a limit |
| (glm, openai) path escape via `..`, definition paths must stay inside the tree | accepted-and-fixed: relative POSIX paths only, the golden root must resolve inside the exported tree, the test root must lie inside the plugin root; tests |
| (glm, openai) code execution from the definition's tree, trust | accepted-and-fixed: stated in the module docstring and the procedure page |
| (glm) dry must refuse when the recorded definition or tree differs | rejected-with-reason: `dry` and `collect` read the tree and definition from `run.json`, so they cannot differ from the build |
| (glm) the built-in pilot definition can drift from the file format | accepted-and-fixed: it goes through the same `parse` as a file; a test resolves it |
| (glm) land the G10a low item first | accepted-and-fixed: `export_tree` now uses the same git environment filter, covered by the existing wiring test |
| (openai) a `run.json` without a definition | accepted-and-fixed: read as the changelog; test |
| (glm) skip the slow test if the uv cache is missing | rejected-with-reason: a test that skips in CI would be counted as covering nothing |

## Internal reviews

Architecture-internal (opus): approve, option 2. Conditions: refuse a plugin that lacks the changelog's helper modules early (done); one test root rule and id rules (done, tested); trust note on the procedure page (done).

Plan-internal (opus): approve with changes. (1) the test session may hold testkit modules imported from the live checkout, so the dry test did not prove the invariant: accepted-and-fixed, the test sets those modules aside for the run and asserts `release_scratch` and `golden_trace` come from the exported tree; (2) build and dry depend on the changelog golden package's surface: accepted-and-fixed, `import_golden` refuses a golden root without `scenario_core`, `driver_replay`, `scenario_support`, `scenarios_release`, `scenarios_modes` in plain words, a test covers it, and the limit is stated above and in the procedure page; (3) one export and warm-up per case: accepted in part, the export is shared by the module (one tree), the uv warm-up stays per build because it is the build's own step; (4) `--definition` with a different `--plugin`, duplicate ids in the definition: accepted-and-fixed (refused, tested); (5) `--plugin` is checked against a name pattern: accepted-and-fixed; (6) `tree.resolve()` in the golden origin check, a bare CalledProcessError in dry, a run.json without `kind`: accepted-and-fixed; (7) the export race and the permanent sys.path entries: inherited from G10a, stated limit.

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| (glm, high) the `list` subparser is registered twice, so `list --plugin` breaks | rejected-with-reason: the reviewer read the diff's old and new lines together; `list` is registered once, and the existing wiring test runs `list` through the command line |
| (glm, medium) the dry guard uses `and`, a release flow captured mid-flow slips through | rejected-with-reason: only a run captured at a step records a `capture_step`; a `release_flow` run has none, so the case cannot occur; the S10 test covers the refusal |
| (glm, medium) the bash-dumped PATH is split on the OS separator | rejected-with-reason: Git Bash hands a native Python a Windows-style PATH (`;`), the folder is compared as a posix path; shown by the dry test passing on Windows and in WSL |
| (glm, low) test isolation, `sys.path` growth | stated limit (the CLI loads one plugin per process; carried over from G10a) |
| (openai, high) `KEEP_FROM_REPLAY` read after `s.env` was cleared | accepted-and-fixed: the overlay had no effect (the scratch handle shares the run's env dict) and is removed |
| (openai, high) the dry check and the model run share one run folder | accepted-and-fixed: the procedure page says the dry check gets a build of its own |
| (openai, medium) a cached `golden` package serves a second plugin in one process | accepted-and-fixed in part: the origin check now names the exact golden folder of the selected plugin; two plugins in one process stay unsupported (one plugin per command line) |

## Internal code review (opus, round 1) and the doubt/spec rounds

Code review at 73c87b3: no high finding. Medium, accepted-and-fixed: the bash that sources `env.sh` inherited the caller's whole environment (secrets, `GIT_DIR`): it now starts from the scratch's allowlisted environment; `dry` accepted step-built runs captured at `prepare` and replayed a flow they never ran: only `release_flow` runs are replayed now (test for S3 and S10). Low, accepted-and-fixed: a malformed `scenarios` or `test_roots` field was tolerated silently (refused now, tested); the cross-module private helper names became `jsonable` and `shell_quote`; the fixtures got a named predicate and the loader fixture sets the cached `golden` package aside; the docs name the covered scenarios instead of claiming all. The head moved, so the cascade was re-run at the final head.

## Round 2 (head 2257a23): code review lows and doubt review, dispositions

Accepted-and-fixed in code: `dry` refuses a run folder that already holds `dry_steps.json`, `final.txt` or `transcript.jsonl` (one replay, never over a model's run), and `collect` refuses a folder holding both a dry replay and model evidence (doubt, medium); plugin-name check uses `fullmatch`; the type check of `scenarios`/`test_roots` runs before the entry count; the refusal message names the built kind; `write_env_sh` takes the plugin root as a required argument; the `ghbin` PATH filter compares case-normalised. Docs: the "no API key" sentence names what `env.sh` unsets; the scenario list is described as a one-way check; a `differs` for an unanalysed scenario is no proof of a broken harness.
Rejected-with-reason: the dead proxy stays unset in `env.sh` (a model-run file the shell sources; the `gh` seam, `UV_OFFLINE`, `GIT_ALLOW_PROTOCOL=file` and dummy gh host remain; the proxy was removed for the launched claude process that needed the API, and G10a's equality fixtures pin `env.sh` byte for byte); the `jsonable` import across commands and `Conversion.from_run` re-validation stay (run.json is written by the same harness; trusted input, stated in the module docstring); the uv test's degraded branch stays (the wrapper is POSIX-only by design); PWD/SHLVL in the dumped env do not reach the trace.

## Round 3 (head 98723f1): final cascade, stated limits

Spec PASS, code and doubt: no high or medium. Remaining lows, stated limits: (1) a `dry` that dies half-way leaves no marker, so a second `dry` is not refused; it fails closed (a damaged scratch does not come out IDENTICAL) and the procedure is to throw the build away; (2) `collect` prints `differs` and exits 0 (a `differs` is information for fault and unanalysed scenarios, not a failure); (3) [superseded in round 4: `dry` now refuses fault-hook scenarios] (4) `env.sh` unsets four named keys, not `GH_TOKEN` variants (older code, outside this unit); (5) the guard test covers the `final.txt` branch of the refusals; the `dry_steps.json` and `transcript.jsonl` branches are the same code path.

## Round 4 (coordinator's cascade at 98723f1): every scenario accounted for

The coordinator's spec review rejected "four traces held in CI, the rest not analysed". Every changelog scenario was built, dried and collected again (47 scenarios, 52 builds) and classified. Equal and held in CI: S1 (both layouts), S1d, S1t, S2g, S2a, S2u (both layouts), S5a, S5b, S11a, S12a, S12b, S12c, S14a-e, S15, S16a-d. Refused by code, with a reason: 18 scenarios built at a single step (S3, S3b, S3c, S4, S6, S7a-c, S8, S8b, S9, S10, S17a/b, S18a-c, S19), six with a fault hook that the golden test runs between two steps and `run.json` cannot carry (S2h, S2m, S2s, S11b, S16e, S16f), and S13, a dispatched run that waits for a person's merge and has a second pass.
Harness bug found and fixed: `dry` dropped the flow's `skip` list, so S12c (which skips the tag push) differed; `skip` is passed now and S12c is equal. `dry` also refuses a flow setting it does not know, writes `dry.started` before the replay (a replay that dies half-way marks the run as used; `collect` reads it as dry evidence), compares the `ghbin` folder by resolved path, and the run definition is read back through `parse`. The golden-root import checks the helper modules before importing anything and puts the plugin's test root ahead of the testkit on `sys.path`. Stated limit unchanged: `collect` prints `differs` and exits 0; the procedure page says only the printed line counts.

