Goal: Bring the shared test suite duration down: cheaper slow tests, one git process per fold, and the Windows job sharded from the CI group map
Reason: shared/tests is the local F0 critical path and the single 33-minute Windows job is the CI critical path; operator target about 30 minutes from code-done to merged
Reference: .shipwright/planning/iterate/2026-11-30-shared-tests-duration.md
Affected ACs: FR-01.17.AC08
AC item: {"ac": "FR-01.17.AC08", "confirmed": false, "decided_by": "code", "files": [".github/workflows/windows-tests.yml", "shared/scripts/lib/ci_groups.py", "shared/scripts/lib/ci_groups_windows.py", "shared/scripts/tools/ci_test_groups_windows.py", "shipwright_test_config.json"], "kind": "unchanged"}
AC decisions: [{"ac": "FR-01.17.AC08", "mode": "auto", "answer": "auto", "kind": "unchanged", "answered_via": "none", "decided_by": "code", "confirmed": false}]
