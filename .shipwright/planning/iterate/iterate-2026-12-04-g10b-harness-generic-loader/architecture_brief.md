# Architecture brief: the run harness finds its plugin through the conversion definition

## What is being decided
The run harness in `shared/testkit/` (moved there by the previous unit) exercises a plugin's skill with a model inside a throw-away project and compares the result with the recorded replay. It still names the changelog plugin, its seven scenario modules and its skill folder in code, and the "replay without a model" command of the original external harness was left out. The conversion generator needs the harness to start from a plugin's definition file, and the operator needs the model-run procedure written down.

## What already exists here
The definition file format and its validator (`conversion_definition`), the golden-root convention of the changelog pilot (a package of scenario modules with a SCENARIOS dict per module), the replay driver, and the harness modules.

## Options
1. Leave the harness changelog-only and describe the second plugin's wiring later.
2. A small loader that reads the definition (plugin root, skill path, the plugin's own test root, scenario ids), finds the scenario modules by the golden-root convention, and replaces the fixed names; the replay command ported onto it; a hand-written procedure page.
3. Extend the definition schema with an explicit list of scenario modules and a harness section, and drive everything from it.
4. Rewrite capture, prompts and evidence to be plugin-neutral now.
