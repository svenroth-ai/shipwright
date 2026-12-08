Goal: The cross-check audit accepts references to retired requirements and still reports unknown ones
Reason: D2 compared event references against live requirements only
Reference: plugins/shipwright-compliance/scripts/audit/group_d.py
AC item: {"ac": "FR-01.10.AC29", "confirmed": false, "decided_by": "code", "files": ["plugins/shipwright-compliance/scripts/audit/group_d.py"], "kind": "add", "new_text": "Given a recorded change names a requirement that has since been retired, when the cross-check audit runs, then it accepts that reference; and given a recorded change names a requirement the requirement list does not contain at all, neither live nor retired, then the audit still reports it.", "owner_fr": "FR-01.10"}
AC decisions: [{"ac": "FR-01.10.AC29", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
