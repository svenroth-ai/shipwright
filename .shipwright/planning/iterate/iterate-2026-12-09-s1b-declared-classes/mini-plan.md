# Mini-plan: S1b declared "proves no requirement" classes (run iterate-2026-12-09-s1b-declared-classes)

Goal: generalise the existing `covers_none` mechanism from a Shipwright-internal catalog to a feature any repo can use.

Work:
1. New shipped vocabulary `shared/config/test_classes.json` (`tooling`, `infra`, both rule `no-requirement-link`), loaded by `lib/test_class_marks.py` from the plugin root (path derived from the module location). Missing or malformed -> `VocabularyError` -> the F11 gate returns `cannot enforce`. A class is declarable only when its rule has an implementation for python, typescript and javascript (`RULES`); anything else is refused.
2. Repo catalog moves to `.shipwright/config/shipwright_test_classes.json` (`{"version":1,"files":{path:[class,...]}}`), read at the merge-base only. Exact test-file paths, no globs. Unknown or unevaluable class names in it -> `cannot enforce`. Migration: when the merge-base has no content at the new path, the legacy list `shared/config/infra_test_paths.json` at the merge-base is the base (every label allowed per file); once the new path exists the legacy path is not read. No catalog at the merge-base = empty.
3. A catalog entry added in the same change grants nothing: the marker is ignored, the test keeps `untagged-added`, and a warning says why (plus a catalog-differs warning naming the new entries).
4. TS/JS marker `// @covers-none <class>`: one class word, directly above one `test(`/`it(` or on its own line, never inherited from `describe`; block-comment form, extra/missing word, two markers invalid; a marker beside no declaration warns. Read through `_tag_binding_infra.class_marks`, which returns the one `ClassMarks` object for any language (Python reader unchanged apart from dropping the hard-coded label set).
5. A test with a tag/manifest link and a class together stays `bad-infra-class` (also for files outside the catalog).
6. Tests: vocabulary, rules, grammar in Python/TS/JS (valid + invalid, five TS/JS suffixes), catalog selection/migration/stale legacy entry, real-git gate cases in a repo with no `shared/`, missing vocabulary.
7. Docs: `docs/hooks-and-pipeline.md` (the declared-classes bullet), `docs/guide.md` claim-gates line, CODEOWNERS, F0 reach list path; convention drop for the `covers_none` bullet.

Not in this unit: traceability reporting and the ratchet (S1c), the (T)-pointer binding rejection, conversion_binding.py, any signature scheme.
