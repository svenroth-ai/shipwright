Goal: test-evidence.md becomes a per-requirement drill-down plus the real full-suite runs; the per-event progression moves out (RTM carries the history); the file stays for the WebUI and the verifiers
Reason: Intent pyramid U6a2: the report repeated the RTM timeline (hundreds of rows) and listed non-full runs as full suites
Reference: intent-pyramid brief section 9, unit U6a2
Affected ACs: FR-01.10.AC19
AC item: {"ac": "FR-01.10.AC19", "confirmed": false, "decided_by": "code", "files": ["plugins/shipwright-compliance/scripts/lib/test_evidence.py"], "kind": "add", "new_text": "Given the test evidence is read, when it is produced, then it lists one row per requirement with its latest test result and the state of each test layer, and names as full-suite runs only runs that reach at least half of the largest run recorded, so a partial run is never presented as the whole suite and the change-by-change history stays in the traceability evidence.", "owner_fr": "FR-01.10"}
AC decisions: [{"ac": "FR-01.10.AC19", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
