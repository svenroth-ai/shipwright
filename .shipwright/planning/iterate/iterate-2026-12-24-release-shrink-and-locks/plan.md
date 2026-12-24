Goal: A release passes a legitimate evidence shrink after the operator's yes and is not stopped by its own lock files
Reason: Both stopped real releases with no way forward through the release tool
Reference: #1346, #1351
AC item: {"confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given a release stops because a regenerated evidence document is far smaller than the committed one, when the operator has approved it and continues the release with the override, then the release goes on and names the documents the override covered.", "owner_fr": "FR-01.09"}
AC item: {"confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given the release's own steps left empty lock files beside the changelog and the event log, when the release is committed, checked and closed, then those files do not stop it.", "owner_fr": "FR-01.09"}
AC decisions: [{"ac": "FR-01.09.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}, {"ac": "FR-01.09.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
