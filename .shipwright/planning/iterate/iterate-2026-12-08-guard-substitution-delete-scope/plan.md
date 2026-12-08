Goal: The command guard stops a forced push written inside a quoted command substitution, and no longer keeps its own recursive-delete rule.
Reason: Follow-up to the shell guard change of the same day; the host application checks critical-path removals itself.
Reference: FR-01.05
Affected ACs: FR-01.05.AC09, FR-01.05.AC15
AC item: {"confirmed": false, "decided_by": "code", "kind": "restore", "restores_ac": "FR-01.05.AC09"}
AC item: {"ac": "FR-01.05.AC15", "confirmed": true, "decided_by": "operator", "kind": "remove", "old_text": "Given an assistant works in PowerShell, when it is about to delete a drive, the file system root or the user's home folder with all its content, then the shipwright-build plugin stops it; deleting a folder inside a project runs untouched."}
AC decisions: [{"ac": "FR-01.05.AC09", "mode": "auto", "answer": "auto", "kind": "restore", "answered_via": "none", "decided_by": "code", "confirmed": false}, {"ac": "FR-01.05.AC15", "mode": "asked", "answer": "yes", "kind": "remove", "answered_via": "operator", "decided_by": "operator", "confirmed": true}]
