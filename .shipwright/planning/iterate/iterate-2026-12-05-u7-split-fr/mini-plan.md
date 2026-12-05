# Mini-plan U7: split FR-01.01 (one split per iterate)

Goal: FR-01.01 keeps the pipeline criteria (AC01-08, AC39). AC09-12 move to a new FR "Technology profile selection" (CAP-01), AC13-22 and AC30-38 move to a new FR "Architecture rules per technology profile" (CAP-06 Extend). The brief names AC09-12 as profile selection and AC13-38 as architecture rules.

Steps
1. Run `shared/scripts/tools/fr_split.py` with a grouping file (dry run, then --apply). The tool moves criteria without rewording, re-points the test tags (22 files), records the AC-Move-Map and the AC coverage baseline/registry rename, and runs the conservation checks.
2. One test (test_deploy_target_none) tags AC01 (pipeline) and AC09 (profile: no hosting target ends the pipeline after release notes); use --allow-shared-tests, record in ADR.
3. Hand edits after the tool: Capability column of the architecture-rules FR = CAP-06; Scenario paths: SCN-05 passes the profile FR and the rules FR, SCN-02 also passes the profile FR.
4. Verify: D1 drift report no longer routes FR-01.01; F0 via f0.py; verify_local.py.
5. Finalization: ADR via decision drop, changelog drop, F5/F5b/F5c, F6, F6-verify.

Test strategy: data-only change; existing tests (fr_split, drift, rtm, requirement gates) exercise the catalog. No new code.
