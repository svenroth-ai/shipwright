Goal: The boundary coverage report and the compliance contract load their sibling plugins from an installed plugin cache, not only from a Shipwright checkout.
Reason: In a target project the report aborts at import, and the compliance contract resolves a stale orphaned plugin tree or nothing.
Reference: follow-up of PR 1254 (documented script calls from a target project)
AC item: {"confirmed": false, "decided_by": "code", "kind": "restore", "restores_ac": "FR-01.06.AC15"}
AC item: {"confirmed": false, "decided_by": "code", "kind": "restore", "restores_ac": "FR-01.06.AC16"}
AC item: {"confirmed": false, "decided_by": "code", "kind": "restore", "restores_ac": "FR-01.13.AC01"}
AC decisions: [{"ac": "FR-01.06.AC15", "mode": "auto", "answer": "auto", "kind": "restore", "answered_via": "none", "decided_by": "code", "confirmed": false}, {"ac": "FR-01.06.AC16", "mode": "auto", "answer": "auto", "kind": "restore", "answered_via": "none", "decided_by": "code", "confirmed": false}, {"ac": "FR-01.13.AC01", "mode": "auto", "answer": "auto", "kind": "restore", "answered_via": "none", "decided_by": "code", "confirmed": false}]
