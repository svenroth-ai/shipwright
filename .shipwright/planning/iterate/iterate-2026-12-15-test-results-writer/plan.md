Goal: Build the F5 test-results record, its ledger counts and the surface block from the staged report files with a script, so no count is typed by the agent.
Reason: An auto-mode classifier read the hand-written F5 record as fabricated test results and blocked unattended runs twice (13 Dec 2026).
Reference: operator brief 13 Dec 2026, part 3 (parts 1 and 2 follow as separate iterates)
Affected ACs: FR-01.10.AC31
AC item: {"confirmed": false, "decided_by": "code", "files": ["shared/scripts/tools/append_iterate_entry.py", "shared/scripts/tools/build_test_results.py"], "kind": "add", "new_text": "Given a finished test run with its report files, when the iterate skill records the run's test results, then every count comes from those report files, and a missing, foreign or failing report stops the recording instead of producing a record.", "owner_fr": "FR-01.10"}
AC decisions: [{"ac": "FR-01.10.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
