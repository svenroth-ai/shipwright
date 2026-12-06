# Mini-plan: u8a-bind-select (intent pyramid U8a)

## Approach
1. Bind: `pytestmark = pytest.mark.scenario("SCN-xx")` on 15 existing test files (SCN-03 release + deploy health and way back, SCN-04 adopt stamp chain, SCN-05 profile resolution / brief / rules CLI, SCN-06 security finding to triage and the operator decision, SCN-07 parallel merge cascade and culprit attribution, SCN-08 grade CLI, SCN-10 audit run and group I). Register the marker in every pytest config that registers `covers`. The test-tag gate treats `scenario` like `covers`/`covers_none`: classifying a test is not editing it.
2. Code (TDD, new modules, each under 300 lines): `scenario_index` (marks by AST), `scenario_reach` (graph of names, hop distance), `scenario_select` (cap, budget, ranking: pure), `select_scenarios` (CLI: config, diff, `--check`, `--json`, exit 0/2/3/5), `measure_scenario_selection` (`time`, `history`).
3. Measure: run every bound scenario in WSL for its minutes (config), replay the selection on the last 20 squash merges of origin/main, report each iterate that misses the target with numbers.
4. Docs: `docs/hooks-and-pipeline.md` (new section next to the F0 unit selection), spec (FR-01.11 AC103 to AC105), ADR drop, changelog drop.

## Alternative considered
Selecting by the existing unit selection (`suite_selection`, test roots): rejected, a root holds hundreds of tests, so it cannot tell which end-to-end scenario a change can break; its reading of "names" is reused instead (same tokens, same names), only the granularity differs (one test file instead of one root, followed through ALL code that names a file, not only shared code, because the scenario tests sit in plugins).
A registry file listing scenario to test files instead of a mark: rejected, the brief and the operator ask for a marker, and a mark on the test cannot drift from the test the way a list can; the AST read plus `--check` is the two-way guard (a mark naming a scenario the intent lacks, a scenario with neither mark nor reason).
Ranking by FR overlap only: kept as the first sort key when the caller gives the change's FRs (`--frs`); without them the reach score decides, because the spec's `## Scenario paths` has no path for most scenarios yet.

## Risks
- The 300-line cap and the bloat baseline: two bound files were at their baseline (`test_audit_group_i.py` 301, `test_rollback_e2e_cli.py` 465); the mark replaced blank lines, net zero.
- Golden release tests only run in WSL (they need a POSIX shell): the minutes are measured there; the Windows-native run cannot time SCN-03.
- The measurement replays history against TODAY's bindings and code graph: a file deleted since reaches nothing. Stated in the tool and the report.
