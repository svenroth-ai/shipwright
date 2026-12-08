Goal: Close compliance findings G4 and H1 without changing behaviour or losing a test.
Reason: The audit reported a closed triage card without a status event and 13 oversize files missing from the bloat baseline.
Reference: .shipwright/planning/iterate/2026-12-08-compliance-g4-h1.md
Affected ACs: FR-01.11.AC100
AC item: {"ac": "FR-01.11.AC100", "confirmed": false, "decided_by": "code", "files": [".shipwright/config/shipwright_bloat_baseline.json", ".shipwright/config/shipwright_test_config.json", "plugins/shipwright-design/scripts/checks/check-design-gates.py", "shared/scripts/lib/campaign_stop_guard.py", "shared/scripts/lib/campaign_stop_records.py", "shared/scripts/lib/compliance_refresh.py"], "kind": "unchanged"}
AC decisions: [{"ac": "FR-01.11.AC100", "mode": "auto", "answer": "auto", "kind": "unchanged", "answered_via": "none", "decided_by": "code", "confirmed": false}]
