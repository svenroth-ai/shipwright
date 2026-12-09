Goal: The hook-text test no longer fails when the hook's interpreter fails once under load
Reason: the test judged one block by a single hook run; a transient interpreter failure makes the hook over-block, which reddened shipwright-build in a parallel F0 run
Reference: plugins/shipwright-build/tests/test_git_bypass_guard_hook.py
AC item: {"confirmed": false, "decided_by": "code", "kind": "exempt"}
AC decisions: [{"ac": "none", "mode": "auto", "answer": "auto", "kind": "exempt", "outcome": "no-observable-change", "answered_via": "none", "decided_by": "code", "confirmed": false}]
