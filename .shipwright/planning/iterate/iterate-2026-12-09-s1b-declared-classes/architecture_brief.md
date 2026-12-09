# Architecture Brief: declared "proves no requirement" test classes for consumer repos

## The problem

The F11 tag gate makes every test an iterate adds or edits name the requirement it proves. A repo whose tests include harness or tooling tests (they prove no requirement) has only one way out today: a Python-only marker honoured for files listed in a catalog that exists only inside Shipwright's own repo and is read from the Shipwright plugin tree. Product repos with TypeScript tests have no declared, checkable way to say "this test proves no requirement", so they either tag tests with requirements they do not prove or exempt them one by one.

## What already exists here

- `@pytest.mark.covers_none("tooling"|"infra")`, honoured only for a file named in `shared/config/infra_test_paths.json` as it stood at the merge-base.
- Per-test exemption records in the F5c entry (`fixture-or-helper`, `mechanical-refactor`, `tag-misfit`).
- The compliance collector's TS/JS tag grammar (`tag:` arrays, `// @covers`).
- `bad-infra-class` finding for contradictions (a class and a requirement tag together).

## What would newly, permanently exist

A shipped vocabulary file of declarable classes with rules checked in code, a per-repo catalog file under `.shipwright/config/` that maps exact test-file paths to those classes, and a TS/JS comment marker read by the same gate. The Shipwright maintainers keep the vocabulary and the rules correct; each repo's owners keep their catalog correct, and the gate reads the catalog only as it stood at the merge-base.

## Options on the table

- **A:** Generalise the existing mechanism: vocabulary shipped with the plugin, per-repo catalog in `.shipwright/config/`, a TS/JS marker form beside the Python one.
- **B:** Leave the mechanism Python-only and let product repos use per-test exemption records for their non-requirement tests.
- **C:** Let a repo's config define its own classes and their rules.
- **D:** Do nothing; product repos tag tests with the nearest requirement.

## Constraints that are not negotiable

A same-change catalog entry must never approve its own test; no globs in the catalog; the vocabulary must not be supplied by the project under test.
