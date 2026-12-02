# Mini-plan: U10 / Q9 a pending note can be marked breaking (medium)

Spec: .shipwright/planning/iterate/campaigns/dfp-changelog-followups/sub-iterates/U10-q9-breaking-marker.md

## Approach
- One definition of the marker in a new stdlib-only `shared/scripts/lib/changelog_drop_marker.py`: a drop named `<run_id>_NNN.breaking.md` is breaking; no suffix is "not breaking". It shares the counter space with plain names.
- Writer `write_changelog_drop.py --breaking` (finalize-bundle: `changelog[].breaking`); idempotence is per marker.
- Aggregator renders marked bullets first under `### Breaking Changes` (only there), unmarked output is byte-identical.
- Version: `suggest_version_bump(..., breaking_drops)`; `setup-changelog.py` loads the marker module by file path (plugin and shared each have a `lib`) and counts pending marked drops; reason `breaking change (marked drop)`.
- Docs: SKILL.md Step 3, changelog-format.md (golden approved path: re-pin with new scenario S3c), F4.md, F-finalize-bundle.md, guide, hooks-and-pipeline.

## Tests
shared/tests: writer naming/counter/idempotence, aggregator heading, old drops byte-identical. plugin L1 boundary test runs writer, setup and aggregator as scripts in a scratch git repo (1.2.3 -> 2.0.0; same text unmarked -> 1.2.4). Golden S3c (frozen trace).

## Alternative approach considered
Marker line inside the text: rejected, it changes what old readers render and puts a parseable field into prose.

## Risks
A consumer with a new writer and an old aggregator renders the bullet under its category (still correct text, no heading, no major bump). The file-name marker is invisible to old readers on purpose.
