# Model runs with the run harness: the operator procedure

The run harness (`shared/testkit/runscenario.py` and the `fullrun_*.py` modules next to it) puts a plugin's skill in front of a
real model, inside a throwaway project, and shows where the model's behaviour differs from the recorded replay. This
page is the procedure an agent follows to do that. It is written for the changelog plugin, the one plugin whose
golden scenarios exist; other plugins work as far as the limits at the end allow.

Nothing here is real: `gh` is a local stand-in, `origin` is a local bare repository, the API keys the shell's `env.sh` names (Anthropic, OpenAI, OpenRouter, GitHub token) are unset and the replay runs on an allowlisted environment.

## Who does what

- **The harness** builds the scratch project, the prompts and the environment, and afterwards collects and compares. It
  never starts a model. `launch` is disabled (operator decision 2026-11-22): there is no headless `claude -p` with
  `bypassPermissions`.
- **The agent** (a Claude Code session, the one that read this page) spawns the model step: one **Opus subagent per
  scenario**, given `<out>/prompt-sub.md` as its whole task. The model runs are the only place this procedure needs Opus;
  the agent itself and any other helper stay on their usual tier.
- **The operator** approved the number of runs and the model tier at gate 1 of the conversion (the model-run budget). A run
  outside that budget needs the operator's word first.

## Where things live

| What | Where |
|---|---|
| Exported repository trees (`git archive` of HEAD, read-only) | `$SHIPWRIGHT_FULLRUN_HOME/t-<sha8>`, default `~/shipwright-fullrun` |
| One run (scratch project, prompts, evidence) | the folder you pass as `--out` |

Rules the build enforces: both folders are **outside** the repository and outside the main checkout that holds a worktree
(a run holds nested git repositories), neither path contains whitespace (the prompt uses them unquoted), and `--out` is empty or new
(one build per folder). The trees are shared by every run at one commit; delete a tree when its runs are finished.

## Procedure, one scenario

All commands run from the repository root; `runscenario.py` starts from any folder.

1. **List** what the plugin offers: `uv run shared/testkit/runscenario.py list`. The golden modules of the plugin list its
   scenarios; the conversion definition (see below) names the plugin and may list ids, each of which must exist (a golden scenario the
   definition does not list stays buildable).
2. **Build:** `uv run shared/testkit/runscenario.py build <scenario-id> --out <run dir> [--layout legacy|drops]`.
   The build runs the scenario's own set-up up to the point where the model takes over and writes `prompt-sub.md`,
   `env.sh`, `run.json`, the gh shims under `ghbin/`, and prints the prompt. It does one online `uv` resolve first;
   the run itself is offline. The build exports the commit `HEAD`, so **commit before you build**: uncommitted changes are not in the run.
3. **Check the harness first (optional but cheap), in a build of its own:** `uv run shared/testkit/runscenario.py dry --out <check dir>`
   (a separate `build` into `<check dir>`, never the run dir the model will use: the replay changes the scratch project, and `dry`
   refuses a folder it or a model has already used) replays the recorded flow over the built scratch with no model. Then
   `collect` (step 5) prints `dry trace IDENTICAL to the committed replay trace`; **a differing dry trace also makes `collect` exit non-zero (after it has written
   `collected/`), but exit 1 also covers other refusals, so the printed `differs` line is the signal.** If it prints `differs` for a scenario in the equal list below, the harness or the scratch is wrong, not the
   model: stop there. Builds at one commit run one at a time (the exported tree is shared and a second build can replace it mid-extract).
   Which changelog scenarios `dry` covers, all 47 accounted for (a test checks the two lists against the golden root):
   - **Equal to the committed trace, held in CI:** S1 (both layouts), S1d, S1t, S2g, S2a, S2u (both layouts each), S5a, S5b, S11a, S12a, S12b,
     S12c, S14a to S14e, S15, S16a to S16d.
   - **Refused, a run built at a single step** (the scenario's test drives the steps one by one, so there is no whole flow to replay):
     S3, S3b, S3c, S4, S6, S7a, S7b, S7c, S8, S8b, S9, S10, S17a, S17b, S18a, S18b, S18c, S19.
   - **Refused, a fault hook** (it runs between two steps in the golden test and is not in `run.json`, so the replay would differ by design):
     S2h, S2m, S2s, S11b, S16e, S16f.
   - **Refused, a dispatched run that waits for a person's merge:** S13 (the replay is one pass, the scenario has two).

   `dry` does not cover the bare-`gh` path: it drops the `ghbin` folder from `PATH`, because a replayed script that found the
   logged-in `gh` shim there would add `gh` calls the replay never makes. A model run keeps that folder, so the shim logs those calls
   with `via: bare`. When reading `diff.md`, a `gh` call logged as `via: bare` that a skill script made is not model behaviour. `diff.md` words such a line neutrally
   (`bare gh on PATH (the model, or a script that found the shim)`) because the log cannot tell the two apart: read it by hand.
4. **Spawn the Opus subagent** with the content of `<run dir>/prompt-sub.md` as its prompt (Agent tool, model `opus`).
   It reads the skill from the exported tree, runs every shell command as `source <run dir>/env.sh && cd <scratch> && ...`
   and ends with its closing summary, the `OPERATOR-QUESTION` and `OPERATOR-ANSWER` lines, one `CMD:` line per command and
   `RUN-END`. Write that final text, **verbatim and unedited**, to `<run dir>/final.txt`. One scenario, one subagent, one
   attempt; a re-run is a new `--out`.
5. **Collect:** `uv run shared/testkit/runscenario.py collect --out <run dir>`. It reads `final.txt` (or a
   `transcript.jsonl` when one exists, or `dry_steps.json` after a `dry`), reads the evidence from the scratch (commits, refs, tags,
   the stub's log, the files) and writes `<run dir>/collected/`: `trace.json` (in the golden format), `evidence.json`,
   `commands.json`, `CHANGELOG.md` and `diff.md`.
6. **Report over several runs:** with the runs below one base folder (`<base>/<run>/collected/diff.md` and `final.txt`):
   `uv run python -c "import sys; sys.path.insert(0, 'shared/testkit'); import fullrun_agg; print('\n'.join(fullrun_agg.summarize('<base>')))"`.

## What is judged

`diff.md` lists, per run: commands the replay ran and the model did not, and the other way round, differences in order,
non-zero exits, the operator questions the model asked against the ones the replay answers, and improvisations (commands the
skill does not name). Read it as evidence, not as a verdict:

- **A disagreement between the replay and the model is decided by the operator, never by the agent or a runner**
  (programme P7, stop 2). The agent reports each one with the run id and the lines of `diff.md` and does not
  re-classify it to make a run pass.
- A model run that stopped early, asked something the replay never asks or skipped a gate is a finding of its own.
- The split of earlier baseline runs (a judgement classification) is data from stop 2, not a pass criterion for a new run.
- A trace that changes without an approved delta stops the campaign (P9); `collect` never edits a committed trace.

## What the harness will not do

- No `launch`: it refuses and points here.
- No outward commands: `gh` is the local stand-in, the gh host and token are dummies, `GIT_ALLOW_PROTOCOL=file` keeps git
  on the local bare remote. The one real outward step of a conversion, the canary, is separate and is approved at gate 1.
- No baseline data and no `compare_runs.py` of the skill-check tool in this repository (decision D66); earlier baseline runs stay
  where they are.
- No private text: run folders, prompts and `final.txt` hold only the synthetic scratch project. Never paste another
  repository's text, a credential or a personal path into a prompt, a scenario or a report that is committed.

## Another plugin

The harness finds its plugin through the conversion definition (`plugins/<name>/conversion_definition.json`, schema
`shared/schemas/conversion_definition.schema.json`): `plugin_root`, `skill_path`, the one `test_roots` entry inside the plugin
and the scenario ids. `--plugin <name>` picks the plugin (default `shipwright-changelog`, which has no definition file of
its own yet and is covered by a built-in one), `--definition <file>` names a definition outside the tree. The scenario
modules are found by convention: `<test root>/golden/` is a package and each `scenarios_*.py` in it holds a `SCENARIOS` dict.

The golden root must provide the changelog's surface: `scenario_core` (with `release_flow`), `driver_replay` (with `ReplayDriver` and `find_bash`), `scenario_support`, and the modules `scenarios_release` and `scenarios_modes`. The loader refuses a plugin without them.

Limits, as of G10b: the capture step, the prompts and the evidence classification still follow the changelog's golden root
(`golden.scenario_core`, `golden.driver_replay`, the release flow, the changelog's command patterns). A second plugin needs a golden root of the
same shape and prompts of its own before a model run makes sense; the generic part is the loading, not yet the prompts.

Running the harness, `dry` included, executes the target plugin's golden modules (Python under its test root). Run it only on definitions and trees that have been reviewed.
