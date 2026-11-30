# Architecture Brief: intent.md parser and advisory audit group P

## The problem
The human-owned intent file (purpose, capabilities, key scenarios) has a fixed format and schema but nothing reads it, so nothing can tell whether the AI-owned side (each FR's capability, each scenario's FR path) agrees with it.

## What already exists here
- `shared/schemas/intent.schema.json` and two fixtures; a test-local reference parser in `shared/tests/test_intent_schema.py`.
- `fr_table_reader` (header-driven FR table reader) and the optional `Capability` column (U1a).
- Detective audit groups A-I in the compliance plugin; group I is advisory (pass plus an "advisory" detail).

## What would newly, permanently exist
Two stdlib parsers in `shared/scripts/lib` (intent.md, the `## Scenario paths` table), two additive fields on the FR row type, and one new advisory audit group P (seven checks) in the default audit run. The maintainers of the intent format keep the parser and the group in step with the schema.

## Options on the table
- **A:** A shared parser module plus a new audit group P that reports on every audit run.
- **B:** Parser only; no gate until the confirmation work (U2a1) lands.
- **C:** Put the cross-checks into the existing group I or the F11 finalize verifier instead of a new group.
- **D:** Do nothing yet.

## Constraints that are not negotiable
No size rule on counts or text length (operator decision); the check must be advisory and silent ("not applicable") for a repo without intent.md.
