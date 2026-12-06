Goal: Stop ac_drift_review.main() leaking the compliance plugin's scripts package into the calling process
Reason: In-process runs poisoned sys.path and sys.modules, so a later test file importing scripts.lib got the plugin's package
Reference: test-order leak reproduced on main b95693ce8
AC item: {"ac": "FR-01.10.AC21", "confirmed": false, "decided_by": "code", "files": ["shared/scripts/tools/ac_drift_review.py"], "kind": "unchanged"}
AC decisions: [{"ac": "FR-01.10.AC21", "mode": "auto", "answer": "auto", "kind": "unchanged", "answered_via": "none", "decided_by": "code", "confirmed": false}]
