# Split FR-01.01 into pipeline, technology profile selection and architecture rules (U7, run iterate-2026-12-05-u7-split-fr)

Campaign intent-pyramid, unit U7, first split (one split per iterate). Unit spec: `.shipwright/planning/iterate/campaigns/intent-pyramid/sub-iterates/U7-split-fr-01-01-leftovers.md`; brief row U7.

## Cut

| Requirement | Capability | Criteria |
|---|---|---|
| FR-01.01 End-to-end delivery pipeline (stays) | CAP-01 | AC01-08, AC39 |
| FR-01.25 Technology profile selection (new) | CAP-01 | AC09-12 |
| FR-01.26 Architecture rules per technology profile (new) | CAP-06 Extend | AC13-22, AC30-38 |

AC23-AC29 do not exist in FR-01.01 (not in the spec before or after the cut). Ids are the tool's next free numbers (FR-01.22 to FR-01.24 were taken). The Capability column of FR-01.26 and the Scenario paths (SCN-05: FR-01.25, FR-01.26; SCN-02 also FR-01.25) were edited by hand after the tool ran.

## Shared test exception

`plugins/shipwright-run/tests/test_deploy_target_none.py::test_deploy_target_none_completes_run_after_changelog` tags AC01 (pipeline) and AC09 (profile: no hosting target ends the pipeline after the release notes). The cut ran with `--allow-shared-tests`; the tag keeps both ids, so neither FR loses coverage (the tool's binding check passed).

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| glm high / openai high: AC23-29 unaccounted for | rejected-with-reason: those criteria do not exist; dry-run move map shows FR-01.01 keeps exactly AC01-08 and AC39 |
| glm medium: new FR ids not pinned | accepted-and-fixed: the tool allocated FR-01.25 and FR-01.26 (checked against tree, registry and origin/main), recorded here |
| glm medium: shared test attribution | accepted-and-fixed: binding check verified, see above |
| glm low: exhaustive scenario sweep | accepted-and-fixed: only SCN-02 and SCN-05 name FR-01.01 |
| glm low: D1 config names FR-01.01 | rejected-with-reason: D1 reads the catalog; the drift report now routes 0 FRs |
| openai medium: validate final diff, include cascade and F11 | accepted-and-fixed: conservation re-run after the hand edits, cascade and F11 recorded |
| openai medium: other splits tracked separately | accepted-and-fixed: next candidates listed in the report (FR-01.11, FR-01.03) |

## Architecture Review

Both external reviewers (glm, openai) answered `approve`: no new mechanism, a data cut with the existing conservation-checked tool. The internal arms did not run: effective complexity is small (below medium), recorded `not_applicable`.

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| glm medium: registry counts 12/38 differ from AC counts 4/19 | rejected-with-reason: the registry stores the highest criterion number per FR, which is 12 and 38 |
| glm low: AC30-AC33 look like profile selection | rejected-with-reason: the brief assigns AC13-38 to architecture rules; AC30-33 concern the bundled plugin profile's rules and matching, kept with the rules |
| glm low: SCN-05 lists FR-01.26 beyond the profile FR | rejected-with-reason: SCN-05 says the profile's rules are enforced, which is FR-01.26's subject; the profile FR is included as asked |
| glm low: shared tests tag AC09 beside other FRs | accepted: recorded under Shared test exception (--allow-shared-tests) |
| openai: no defects | approve |

## Note on the FR-01.01 description

The FR-01.01 table description gained one sentence summarising AC02, AC04 and AC39 (which stay), so its name and description anchor the criteria that remain; no criterion was reworded.
