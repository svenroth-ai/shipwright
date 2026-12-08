Goal: Documented script calls find their declared packages when run inside a target project.
Reason: A plain uv run resolves the environment from the project directory, so packages declared by the plugin are missing there.
Reference: FR-01.10/AC01
AC item: {"confirmed": false, "decided_by": "code", "kind": "restore", "restores_ac": "FR-01.10.AC01"}
AC decisions: [{"ac": "FR-01.10.AC01", "mode": "auto", "answer": "auto", "kind": "restore", "answered_via": "none", "decided_by": "code", "confirmed": false}]
