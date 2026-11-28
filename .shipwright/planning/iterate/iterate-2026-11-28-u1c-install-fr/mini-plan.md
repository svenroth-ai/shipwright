# Mini-plan: iterate-2026-11-28-u1c-install-fr (intent-pyramid U1c)

Goal: mint FR-01.23 (install with a built-in setup check, Claude Code only) in the shipwright spec, with 15 plain-language acceptance criteria read off scripts/install.sh, verify-setup.sh, update-marketplace.sh and check_plugin_cache_sync.py. Tag the existing installer / marketplace / cache-sync tests with covers markers; the ACs with no test stay listed as uncovered (AC05, AC06, AC07).

Steps:
1. Add the FR-01.23 table row (Must, Basis code, Layers unit (inferred)) and the criteria section in spec.md; register the AC maximum in shipwright_ac_registry.json.
2. Tag tests: function-level covers marks in test_installer_shell_scripts.py (AC01-04, 08, 09), module-level pytestmark in the marketplace/cache-sync test modules (AC10-AC14), class-level on TestCliMain (AC15). Baselined files stay at or below their current line count.
3. Move the three catalog-count integration tests and the priority list from 22 to 23 rows.
4. Alternative considered - fold into FR-01.13/FR-01.01 - rejected because the install function has its own readers and test setup (FR-authoring 3c).

Tests: affected pytest roots one root per process, ruff, verify_local, F11 verifier.
