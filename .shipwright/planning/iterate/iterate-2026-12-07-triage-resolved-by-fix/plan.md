Goal: Add a command that closes a triage card as fixed and records the fixing change.
Reason: A shipped fix had no matching decision, so cards stayed open or were dismissed like false positives.
Reference: trg-71bbdb84
Affected ACs: FR-01.14.AC30
AC item: {"confirmed": false, "decided_by": "code", "files": ["shared/scripts/tools/triage_cli.py", "shared/scripts/triage.py"], "kind": "add", "new_text": "Given a finding has been fixed by a shipped change, when the operator closes its entry as fixed from the command line and names that change, then the entry leaves the open and deferred lists and records which change fixed it, so it can be told apart from a finding dismissed as wrong or unwanted; and when the same finding is reported again on a later state of the project, it is recorded as a new entry, because the fix did not hold.", "owner_fr": "FR-01.14"}
AC decisions: [{"ac": "FR-01.14.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
