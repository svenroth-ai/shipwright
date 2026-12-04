# Mini-plan: G10a run harness moved into the shared testkit

Run: iterate-2026-12-04-g10a-harness-modules. Campaign dfp-generator unit G10a. FR-01.11; new AC97.

## Goal
Move the build, collect and report parts of the external stop-3 harness (`runscenario.py` 514 lines, `fullrun_report.py` 413, `gh_model_shim.py`, `agg.py`) into `shared/testkit/`, split into modules under the 300-line cap, with the changelog behaviour unchanged. Not vendored: `compare_runs.py` (D66), the 25 MB `baseline-runs` data. No private text.

## What belongs to which part (decided here; the brief does not list functions)
- Tree and loading (shared by build and collect): `export_tree`, `import_golden`, `all_scenarios`, `warm_uv`, `load` -> `fullrun_tree.py`.
- BUILD: `Captured`, `CAPTURE_AT`, `DEAD_PROXY`, `RUN_FILES_IDS`, `make_project_factory`, `capture`, `inject`, `policy_for` -> `fullrun_capture.py`; `PROMPT`, `PROMPT_SUB` -> `fullrun_prompts.py`; `model_env`, `write_env_sh`, `write_shims`, `_settings` (now `settings`), `_msys`, `_q` -> `fullrun_env.py`; `cmd_build` -> `fullrun_build.py`.
- COLLECT: `RULES`, `READ_ONLY`, `classify`, `parse_transcript`, `model_commands`, `synth_steps` -> `fullrun_classify.py`; `evidence`, `local_reflog`, `evidence_improvisations`, `timeline`, `order_flags` -> `fullrun_evidence.py`; `collect`, `cmd_collect` -> `fullrun_collect.py`.
- REPORT: `write_diff` and its helpers -> `fullrun_diff.py`; `agg.py` (summary of the subagent runs' diffs) -> `fullrun_agg.py`.
- Support: `gh_model_shim.py` verbatim (the build writes the gh shims that call it); `runscenario.py` stays as the small command line (`list`, `build`, `collect`, and `launch`, which stays disabled).
- Stays for G10b: the generic scenario loader, `cmd_dry` (and its `dry` sub-command), the operator procedure document. `collect` keeps its `dry_steps.json` branch (it is part of the moved `collect`), but nothing here writes that file.

## Deliberate differences from the original (all forced by the move, none of behaviour)
1. Exported trees: the original used its own folder (`HERE`); now `WORK_ROOT` = `SHIPWRIGHT_FULLRUN_HOME` or `~/shipwright-fullrun` (a repo folder must not hold exported trees). A run directory (`--out`) or work folder inside the repository or its main checkout is refused (plan review: it holds nested git repositories).
2. Default `--repo`: the repository this file belongs to, not a hard-coded path.
3. `cmd_launch`: the unreachable code after its `raise SystemExit` is dropped; behaviour (always refuses) is the same.
4. `agg.py`: wrapped in `summarize(base)`, run name taken from the path instead of `split(os.sep)[1]`, so it can be tested and works with an absolute path.
5. `_settings` is public `settings`; no behaviour change.
6. The gh shim is copied into `<out>/ghbin` and the shims point at the copy (plan review: the run must outlive the checkout it was built from).
7. The prompt names the dev repository through a `{dev_repo}` field (the `--repo` path) instead of one maintainer's fixed path (plan review).
8. The wiring (list, `build`, then `collect`, in process over a real export of the repository, offline) has its own test, and the command line is started from another folder in a second one; the equality fixture records the sha256 of the four original files.

## Tests (one per moved responsibility, against a small fixed fixture)
`shared/tests/test_fullrun_harness.py` (existing root `shared/tests`, no new CI group): build, collect and report each compare their output for the fixed inputs in `fixtures/fullrun/inputs.json` with `expected.json`, which was produced by running the same inputs through the ORIGINAL harness once (the generator ran both and they were equal). Plus: launch stays disabled; every harness file is at most 300 lines. Tagged `covers FR-01.11/AC97`.

## Risk / limits
- The real `build` of a scenario (git archive, uv warm-up) is not run in CI (needs network); it was run once by hand for S1 and `collect` over a subagent final text. The pure parts and the evidence over a real git scratch are tested.
- Windows-first: the model run environment is Git Bash on Windows; the tests run on Linux CI too (PATH fixture uses POSIX entries only).
