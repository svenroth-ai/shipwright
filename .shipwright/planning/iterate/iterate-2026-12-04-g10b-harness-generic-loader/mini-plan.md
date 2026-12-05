# Mini-plan: G10b harness generic loader, dry mode, operator procedure

Unit spec: the G10b unit spec and the campaign brief section "G10a and G10b". Complexity medium.

## Steps
1. `shared/testkit/fullrun_definition.py`: read a version-2 conversion definition (plugin, plugin_root, skill_path, the one test root inside the plugin, scenario ids), reject non-relative paths, find `<tests_root>/golden/scenarios_*.py`, import them from the exported tree, refuse unknown scenario ids and duplicates. A built-in definition stands in for the changelog pilot, which has no file of its own.
2. `fullrun_tree.py`, `fullrun_build.py`, `fullrun_env.py`: use it (plugin root and skill path come from the definition; run.json records it so `collect` and `dry` need no flags). Low items of G10a: `export_tree` uses the same git environment filter as `repo_roots`.
3. `fullrun_dry.py` + `runscenario.py dry`: ported from the original `cmd_dry` (replay driver over the built scratch under the env.sh environment); refuses a run captured at a single step.
4. Tests: one for generic loading (`test_fullrun_loader.py`), one for dry replay equality against the committed golden traces (`test_fullrun_dry.py`, four scenarios, real build + dry + collect).
5. `docs/harness-model-runs.md`: operator procedure; a line in `docs/hooks-and-pipeline.md`.
6. Spec AC101, ADR drop, changelog drop, finalization.

## Alternative approach considered
Schema extension with an explicit module list (rejected: the schema is G0's frozen contract and the convention already holds for the pilot). Full plugin-neutral rewrite of capture/prompts (rejected: a changed trace could not be told from a port error; later unit).

## Risks
dry equality depends on `uv` resolving offline after one online warm-up (same as the existing build); run time of the dry test (about 80 s for four scenarios).
