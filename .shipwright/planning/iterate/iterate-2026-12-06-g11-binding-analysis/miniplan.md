# Mini-plan: G11 binding analysis and classes (campaign dfp-binding)

Goal: the conversion generator reads a plugin's tests by AST and gives every test exactly one class; a chain gap (a scope requirement without a capability, an acceptance criterion without a test that is not statically skipped) blocks the gate-1 document; campaigns started before the check keep reading.

## Work breakdown

1. `shared/scripts/lib/conversion_binding_paths.py`: static evaluation of `sys.path` insertions (Path/parent/parents/join, for-loops over literal tuples). Unresolved = doubt.
2. `conversion_binding_scan.py`: per test file, units (functions, classes, parametrised cases folded), markers (covers, scenario, skip, skipif, importorskip), imports, dynamic calls as data.
3. `conversion_binding_modules.py`: module index per tree, import resolution against the test's sys.path (conftest chain, inserts, pythonpath), transitive reach, missing-module detection (module-level imports only).
4. `conversion_binding.py`: classification in the brief's order, time bound, counts, deterministic output. `conversion_binding_chain.py`: requirement to capability (rebuilt over shared libs), criterion to test, scenario reach (information), blocking list.
5. `conversion_tools.py binding [--check] [--orphans]`; `conversion_report.py` T0_FILES, binding stamp, gate1 refusal; `conversion_gate1_binding.py` section 2a; glossary entries.
6. `conversion_campaign_units.py` T0_OUTPUTS + stamp constants + T0 text and AC; `conversion_campaign.py init` writes the stamp; golden units file regenerated.
7. Repo views get `files()` (one listing, one fewer git call per read).
8. Docs: both rules files and the gate-hold reference.
9. Fixture: grade pinned at a commit of 2026-12-06 with `expected_counts.json`.

## Tests

Synthetic tests for each class and each missing link; invariants (one class per test, counts sum, deterministic); grade fixture against pinned counts; gate-1 refusal writes nothing; legacy loop extends, new campaign needs binding.json; T0 contract (stamp name equal in both trees).

## Risks

Over-shielding on large roots is intended (doubt shields); time bound 120 s makes the rest uncertain. Measured on grade 7 s, on the changelog pilot fixture 90 s.
