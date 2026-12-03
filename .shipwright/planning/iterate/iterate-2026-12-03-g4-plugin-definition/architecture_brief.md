# Architecture brief: one definition file per plugin for generated conversion campaigns

## The problem
Converting a plugin to deterministic-first is set up by hand today (brief, units, status, paths, test roots, scenarios). A generator can only start a conversion if the facts about the plugin sit in one machine-readable place that can be checked against the repository, in this monorepo and in a customer repository that has no `plugins/<name>/` folder.

## What exists already
- `shared/config/plugin_conversion.json`: the registry of plugins that are already converted, read by the conversion check.
- Other schema files under `shared/schemas/` with a validator beside them; a CI test-group map and the requirement list in the spec.

## What would newly, permanently exist
A JSON schema and a read-only validator and loader library (about 230 lines) plus two checked-in example definitions (the read-only `grade` plugin; the changelog plugin pinned to the pilot's starting commit). Nothing runs on its own; the later generator units call it.

## Options on the table
- A: Do nothing; each generated campaign keeps taking the facts from hand-written briefs.
- B: A new definition file per plugin with its own schema and validator, linked to (not copied from) the existing registry.
- C: Extend the existing registry with the new fields.
- D: Keep the facts in each plugin's manifest file.

## Constraints that are not negotiable
Customer repositories have no `plugins/<name>/` folder and no monorepo-only records (spec, CI test-group map); the registry stays the single source for converted plugins.
