# Mini-plan: G4 plugin definition (run iterate-2026-12-03-g4-plugin-definition)

Goal: `shared/schemas/conversion_definition.schema.json` plus a read-only validator and loader that check a plugin's conversion definition against the repository, and two worked fixtures (campaign dfp-generator brief, section G4).

## Work breakdown
1. Schema (Draft 2020-12): the 16 brief fields plus optional `base_commit`; repo-relative POSIX path pattern (no `..`, drive, glob, trailing slash); `additionalProperties: false`.
2. `lib/conversion_repo_view.py`: read-only views (working tree, or a commit's tree through `git cat-file/show/ls-tree`), so one set of checks serves live and pinned definitions.
3. `lib/conversion_definition.py`: `validate` (shape first, then facts: paths exist, skill under plugin root, scenario axes declared, `match` found) and the monorepo-only checks, each skipped when its source is absent (FR ids in the spec, test roots and group in `suite.ci_groups`, registry entry names the same skill: a link, never a copy); `load_definition` raising one error with every problem; `default_path`.
4. Fixtures under `shared/tests/fixtures/conversion_definitions/`: `grade.json` (pinned to this unit's base commit) and `changelog_p0.json` (pinned to the pilot's P0 base commit 92dfee901).
5. Tests `shared/tests/test_conversion_definition.py` tagged FR-01.11/AC77 (AC added to spec.md): valid, each missing and each wrong field, each missing path, skips, pin, loader, fixtures.

## Alternative approach considered
Extending `plugin_conversion.json` with the new fields. Rejected: that registry is the Tz registry of converted plugins (a_items, b_items, seeded) and would become two sources; a plugin not yet converted would need an entry that does not fit it.

## Out of scope
Placing a real definition inside `plugins/<name>/` (G6 starts campaigns from it), the generator, the inventory tools (G5). Decision d of the brief names that location; this unit ships the loader (`default_path`) and fixtures only.
