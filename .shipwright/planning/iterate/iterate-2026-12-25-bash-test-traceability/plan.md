Goal: Shell tests count for requirements
Reason: Bash-only projects showed every requirement as untested
Reference: #1342
AC item: {"confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given a project that has switched on shell tests, when a comment naming a requirement stands directly above a check in a shell test script, then that check counts for the requirement with its latest result; a comment above a check without a fixed name is reported as invalid, and a project that has not switched them on is read as before.", "owner_fr": "FR-01.10"}
AC decisions: [{"ac": "FR-01.10.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
