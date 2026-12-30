Goal: Routing records of waiting doc notes pass a default secret scan.
Reason: gitleaks reads the field name run_key with a long value as a leaked secret and blocks release pull requests (issue 1363).
Reference: https://github.com/svenroth-ai/shipwright/issues/1363
AC item: {"confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given a release records how it handled a waiting note, when the project's secret scan reads that record, then the scan does not report a leaked secret for it.", "owner_fr": "FR-01.32"}
AC decisions: [{"ac": "FR-01.32.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
