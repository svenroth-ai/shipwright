# Mini-plan: S1c classed reporting and ratchet (campaign test-binding-classes)

Complexity medium. Plan file wins over the unit spec; binding S1c amendment: ids are `file::test name`, a rename is a recorded move, the baseline changes only with a recorded reason, tests cover pure addition, pure removal, rename and swap, a report test removes the last tagged test of a requirement and expects uncovered, product repos adopt S1b only together with S1c.

## Design
1. `verifiers/_tag_binding_class_set.py`: `class_set()` runs the gate's own `classify` over every test of a marker-bearing file (per diff: merge-base manifest, changed paths, body digests; whole tree: head manifest stands for both sides). `load_catalogs()` is the catalog reading moved out of the gate (same behaviour).
2. `verifiers/_tag_binding_class_report.py`: `tree_class_report(root, manifest)` for a working tree; head side = working tree, base side = git at the merge-base (or HEAD at rest); on a branch it regenerates the merge-base manifest and judges per diff like the gate.
3. `collectors/_classed_report.py` (compliance): loads that entry point with the plugin's own lib/scripts packages set aside; `apply_classed` files `classed_tests` {class: [ids]} into the manifest and removes the ids from `untagged_tests`; `generate_file` only (the manifests F11 regenerates are built without it). Schema: optional `classed_tests`.
4. `verifiers/_classed_baseline.py` (pure) + `classed_set_ratchet.py` (check, registered in the claim registry): baseline `.shipwright/config/shipwright_classed_tests_baseline.json` {classed: id -> {class, reason}, moves, retired}. Rules: head baseline equals the honoured set with the honoured class; addition needs a reason; removal needs a retired record or a move; a swap (retire plus non-move add in one change) fails; class change needs a rewritten reason; blank reasons and bad shapes refused.
5. Docs: hooks-and-pipeline (claim table row, ratchet and report section, docstring/docs settled: all read the honoured set), guide 0.8, conversion rules section, tests.md template, F5c reference; convention drop; ACs FR-01.11/AC150, AC151.

## Tests
Real git: report lists classed test under its class only; gate and report agree on one fixture (honoured, same-change catalog entry, refused stand-in correction, class plus tag); last tagged test removed gives MISSING; ratchet: pure addition, pure removal, rename (move), swap, unrecorded, no-baseline; pure judge tests; compliance-session generate_file tests; schema validation.

## Red-before, per criterion
- Report lists a classed test under its class and under no requirement: new machinery, red on a fixture before the change (no `classed_tests` key; the test sits among the untagged ones).
- Swap fails (and addition, removal, rename, retired history, move body check): new machinery, red on a fixture before the change (no ratchet check exists).
- Last tagged test removed gives uncovered: existing collector behaviour, a pinning test that is green on main (stated, not implied).
- Guide, conversion rules, adopt template (`tests.md.template`), iterate reference (F5c): docs, no red-before.

## Seed
This repo's baseline is seeded once from the honoured set with one stated bootstrap reason (the tests were already honoured on main); product repos seed theirs when they adopt S1b (the ratchet fails until the baseline lists their classed tests, and prints the line to add). Branch and trunk reports can differ for a catalog entry added in the same change (it grants nothing on the branch, and counts once merged): the committed traceability file is produced and compared in the same mode.
