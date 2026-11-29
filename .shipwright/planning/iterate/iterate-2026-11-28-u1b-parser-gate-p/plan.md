Goal: Read intent.md and the AI-owned capability and scenario links, and report where they disagree, as an advisory audit group
Reason: Intent pyramid U1b: the human-owned intent file had a schema but no reader, so nothing could say whether the FR Capability column and the scenario paths agree with it
Reference: campaign intent-pyramid U1b, ADR iterate-2026-11-28-u1b-parser-gate-p-intent-parser-and-gate-p
Affected ACs: FR-01.16.AC02
AC item: {"ac": "FR-01.16.AC02", "confirmed": false, "decided_by": "code", "files": ["plugins/shipwright-compliance/scripts/audit/_registry.py", "plugins/shipwright-compliance/scripts/audit/audit_detector.py", "plugins/shipwright-compliance/scripts/audit/group_p.py", "plugins/shipwright-compliance/skills/compliance/SKILL.md", "shared/scripts/lib/_fr_table_columns.py", "shared/scripts/lib/_fr_table_row.py", "shared/scripts/lib/compliance_lifecycle.py", "shared/scripts/lib/fr_table_reader.py", "shared/scripts/lib/intent_parser.py", "shared/scripts/lib/scenario_paths.py"], "kind": "unchanged"}
AC decisions: [{"ac": "FR-01.16.AC02", "mode": "auto", "answer": "auto", "kind": "unchanged", "answered_via": "none", "decided_by": "code", "confirmed": false}]
