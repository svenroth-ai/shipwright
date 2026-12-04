# The changelog run harness (build, collect, report) moved into the shared testkit

Campaign dfp-generator, unit G10a. Spec: the unit spec and brief section G10a and G10b. Complexity medium. New acceptance criterion FR-01.11 AC97.

## Decision

The build, collect and report parts of the maintainer's external stop-3 harness now live in `shared/testkit/`: `fullrun_tree.py` (exported tree, golden imports, run handle), `fullrun_capture.py` and `fullrun_prompts.py` and `fullrun_env.py` and `fullrun_build.py` (build), `fullrun_classify.py` and `fullrun_evidence.py` and `fullrun_collect.py` (collect), `fullrun_diff.py` and `fullrun_agg.py` (report), the verbatim `gh_model_shim.py`, and `runscenario.py` as the small command line (`list`, `build`, `collect`, and `launch`, which stays refused). Every file is under 300 lines (largest 147). The generic scenario loader, the `dry` command and the operator procedure are left to G10b; `compare_runs.py` (D66) and the 25 MB baseline runs are not vendored. The model step stays an Opus subagent the agent spawns.

## Behaviour proof

`shared/tests/test_fullrun_harness.py` runs fixed inputs (`fixtures/fullrun/inputs.json`) through each part and compares with `expected.json`, which was produced by running the same inputs through the ORIGINAL harness (the generator ran both: equal). The file records the sha256 of the four original files. Further tests: `launch` stays refused; list, build and collect run in process over a real `git archive` export of the repository into a temporary work folder (offline, the uv warm-up is replaced), over a transcript, a subagent final text and a hand-made dry steps file, and the scenario package is checked to come from the export (the two testkit modules `release_scratch` and `golden_trace` may come from the live testkit when other tests of the same pytest process imported them first; the contents are the same in CI); a path with whitespace and a run directory inside the repository are refused; the command line starts from another folder (`collect --help` in a subprocess); the shell shim is executable on POSIX; the line cap. A real build of scenarios S1 and S12c with a collect over a subagent final text and over a transcript was also run by hand.

## Deliberate differences from the original (forced by the move)

1. Exported trees live under `SHIPWRIGHT_FULLRUN_HOME` (default `~/shipwright-fullrun`), not in the harness folder; a run directory inside the repository is refused.
2. The default `--repo` is the repository the file belongs to; the prompt names it through `{dev_repo}` instead of one maintainer's fixed path.
3. The gh shim is copied into `<out>/ghbin` and the shims point at the copy, so a run outlives the checkout it was built from.
4. The shell shim and the git hooks the harness writes are made executable (git and a POSIX shell skip a hook or shim that is not; on Windows the call changes nothing), and a build refuses a run directory or work folder that is inside the repository or the main checkout that holds its worktree (`list` and `build` both check the work folder), or that contains whitespace (the model-run prompt uses these paths unquoted).
5. `launch` drops the unreachable code after its refusal; `agg.py` is wrapped in `summarize` (run name from the path, glob-escaped base) so it can be tested.

## What the equality fixtures prove

The three equality tests compare the leaf helpers (policy lines, hooks, env file, shims, prompts, settings, command classification, transcript parsing, step synthesis, diff, evidence over a real git scratch, improvisations, timeline, summary) with the original's output. The orchestration (`cmd_build`, `capture`, `collect`) is covered by the offline wiring test, which checks files, the seam prefix and the three collect sources, not byte equality with the original; the forced-push branch and the reflog parsing are not exercised by a fixture. `fixtures/fullrun/regenerate_expected.py` (not run by any test) regenerates the oracle from the original folder and fails when the moved modules differ.

## Stated limits

- `collect` keeps its `dry_steps.json` branch; nothing here writes that file, a test drives it with a hand-made one, and G10b's `dry` is its real producer.
- Carried over unchanged from the original and not fixed here (they would change what the baseline runs measured): the rule patterns claim the first `git push` of a chained command (`git push origin HEAD && git push --tags` is classified as push-tags plus push-other), the gh-missing PATH scrub compares entries by exact path, git failures read as empty evidence, and `import_golden` guards the tree with an `assert`.
- `export_tree` extracts without a lock (two concurrent builds at one SHA can disturb each other) and needs Python 3.11.4 or later for the tar filter; both carried over from the original.
- The shared testkit still imports the changelog scenario modules, from the exported tree and by name. Making that generic is G10b's loader.
- A build performs the original's online uv resolve (`warm_uv`, under the caller's environment); only the tests replace it. gh and git cannot reach a real remote: the model environment pins a dummy gh host and token, `GIT_ALLOW_PROTOCOL=file`, and the shims.
- The dev-repository fence in the prompt names the repository given by `--repo` (a worktree, when built from one), not the main checkout; it is prompt text, and the general rule not to touch files outside the project root stays.
- `export_tree` trusts an existing `.complete` marker for a sha and the work folder is shared by all checkouts (carried over); `run.json` records the exported sha, not the checkout the harness code came from.
- The equality oracle was generated on Windows; the Linux result is shown by the F0 run (WSL) and CI.

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| (glm, openai) the brief's done criterion "dry reproduces the replay traces in CI" cannot be met without dry | rejected-with-reason: that criterion is G10b's (the unit spec text repeats the group's line; the brief section and the operator's task assign dry and its CI equality to G10b) |
| (openai) remove the test that dry is absent | accepted-and-fixed: the assertion is gone |
| (glm) Linux goldens, locale | accepted-and-fixed: fixtures avoid drive paths and platform paths; F0 runs the tests on Linux |
| (glm) WORK_ROOT and old runs | accepted: documented above |
| (glm) test the dry_steps branch | rejected-with-reason: needs the dry driver; stated limit |
| (glm) line-cap message, WORK_ROOT writability | accepted (message); writability rejected: the folder is the user's own home |
| (openai) smoke through the command line, spaces | accepted-and-fixed: the wiring test |
| (openai) fixtures may carry private text | accepted-and-fixed: inputs are synthetic; checked for user names |

## Internal reviews

Architecture-internal: approve. Its conditions: no private paths or baseline data (done), a test of G10a's own (done), a stated fate for the shim, `agg.py` and `launch` (done above). Its seam suggestion (pass the scenario module in) is G10b's loader, not a G10a edit, because it would change the moved code's behaviour.

Plan-internal (opus): shim path follows the checkout (accepted-and-fixed: copied into the run), hard-coded dev repo in the prompt (accepted-and-fixed), no wiring test (accepted-and-fixed), run directory inside the repo (accepted-and-fixed), no provenance for the oracle (accepted-and-fixed), `GIT_*` leaking into the test scratch (accepted-and-fixed), concurrent export and glob escaping (glob escaped; export lock a stated limit).

## Alternatives rejected

Leaving the harness outside the repo (CI cannot reach it, the next plugin cannot reuse it); rewriting it generically in the same unit (a changed trace could not be told from a port error).

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| (openai, high) the prompt's `source <env.sh> && cd <repo>` is unquoted, a path with a space breaks it | accepted-and-fixed: the build refuses whitespace in the run directory and work folder instead of changing the prompt (the prompt text is what the baseline runs measured) |
| (openai, glm) shim and hooks are not executable on POSIX | accepted-and-fixed: `chmod 0o755` on the shim, the post-receive, pre-commit and pre-receive hooks; a test asserts the shim mode on POSIX |
| (openai, glm) the wiring test uses the live checkout as the tree and only the final.txt branch | accepted-and-fixed: the test now exports the repo for real (git archive into a temp work folder), runs list, build and collect in process over a transcript, a subagent final text and a dry steps file, and checks the scenario package comes from the export |
| (glm) PATH scrub by exact path; export race; regex of chained pushes | rejected-with-reason for this unit: byte-equal to the original, listed under the limits |
| Doubt review (opus, medium): the in-repo refusal compared with `--repo` only, `list` skipped it | accepted-and-fixed: the refusal covers the work tree and the main checkout, in `list` and `build`, with a real worktree test |
| Doubt review (opus, medium): the oracle is not reproducible, orchestration not byte-compared | accepted-and-fixed in part: the generator is committed; the claim is narrowed (section above); seam prefix asserted |
| Doubt review (opus, low): dev fence, uv resolve, `.complete` trust | stated limits |
| Code review (opus): hooks not executable | accepted-and-fixed (above) |
| Code review (opus): implicit string concatenation inside two lists | accepted-and-fixed: explicit variables, output byte-identical |
| Code review (opus): unused `mods`, dead launch flags, docstrings that say verbatim/unchanged, bare `python` in the usage text, WORK_ROOT inside the repo, dev-repo literal in the fixture | accepted-and-fixed, except the literal: it is the original prompt's text kept as data to prove equality, not a private value |

## Final cascade rounds

Round 1 (head 2e73626): spec pass, code review with six low items, doubt review with two medium and five low doubts. All six lows and both mediums were handled in code or in this record (executable-bit test now asserts the shim files on every platform, unused fixture parameter dropped, the equality scratch isolates the home and XDG git config, the capture docstring no longer says unchanged, the wording of the proof sections matches the tests, the repository guard covers the main checkout and `list`, the oracle generator is committed). Round 2 re-ran the cascade at the new head.
