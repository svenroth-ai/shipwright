# Plugin definition: one checked description per plugin

Campaign dfp-generator, unit G4. Spec: the unit spec and brief section G4. Complexity medium.

## Decision

A plugin's conversion is described once in `conversion_definition.json` (shape: `shared/schemas/conversion_definition.schema.json`, the 16 fields of the brief plus an optional `base_commit`). `shared/scripts/lib/conversion_definition.py` validates it (shape first, then facts: every named path exists, the skill lies under the plugin root, scenarios use declared axes, a `match` pattern is found) and loads it. The monorepo-only checks (FR ids in the spec, test roots and group in `suite.ci_groups`, the registry entry names the same skill) run only where their source exists. `shared/config/plugin_conversion.json` stays the Tz registry; the definition links to it by plugin name and skill path and copies nothing. Two fixtures: `grade.json` and `changelog_p0.json` (pinned to the pilot's P0 base commit `92dfee901`).

## Architecture Review

External (glm and openai): both `approve`. Internal (architecture-internal-reviewer): `revise`, not a reject. Taken: a pinned fixture is validated against its own commit (a read-only commit view), and the fixture is run through the validator in the normal test suite; paths are pattern-checked, link-contained and exact-case. Not taken, with reason: cutting the required fields (the brief fixes the 16 fields; the validator reads them all); reporting skipped checks in the result (a source that is present but unreadable is now a problem, a source that is absent is the customer case the brief asks to skip).

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| glm: the commit view doubles the code surface | rejected-with-reason: the brief pins the changelog definition to the P0 commit, whose paths have since moved; one small read-only view serves that |
| glm and openai: a shallow clone lacks the pinned commit | accepted-and-fixed: CI checks out the full history; an unavailable commit is a named problem and the fixture test skips |
| openai: one snapshot for every fact | accepted-and-fixed: FR ids, groups and registry are read through the same view; a test changes the working tree under a pinned definition |
| openai: a present source that is malformed | accepted-and-fixed: reported as a problem; an unconverted plugin has no registry entry and passes |
| openai: links out of the repository | accepted-and-fixed: working-tree paths are walked name by name and resolved inside the root; a test covers an outward link (skipped where links are unavailable) |
| glm: case sensitivity | accepted-and-fixed: exact-case walk |
| glm: thin profile and test roots, duplicate scenarios | accepted-and-fixed for duplicates; test_roots stay required for every profile (the brief lists the field) |
| glm: library version | rejected-with-reason: jsonschema is already used by other shared modules |

## Internal plan review (opus-plan-reviewer)

Taken: a spec with text but no readable requirement is a problem, not a skip; a view failing mid-check becomes a problem (one `DefinitionError` as promised); the default is the working tree (`use_pin=False`), fixtures opt in; the grade fixture is also validated against the live plugin; `git ls-tree -z` for names; a length cap on `match`; the rules document names the definition. Not taken: `plugin_root: "."` (recorded as unsupported in the schema), one `ls-tree` index instead of a git call per question (seconds on a fixture), symlink parity for the pinned view (a git symlink counts as a file there; recorded as a known limit).

## Self-Review (7 items)

1. Spec Compliance: pass. Schema, validator, loader, both fixtures, tests, AC77.
2. Error Handling: pass. Every problem is returned; unreadable sources and failing views are problems.
3. Security Basics: pass. Read-only; path pattern, exact case, link containment, 40-hex commit, git with list arguments, capped `match`.
4. Test Quality: pass. 72 tests plus one skip.
5. Performance Basics: pass. The pinned view is a git call per question, fine for a fixture.
6. Naming & Structure: pass. Two lib modules under 300 lines, one schema, no bloat entry.
7. Affected Boundaries: pass. Both fixtures were loaded through the loader against their pinned commits and the working tree.
