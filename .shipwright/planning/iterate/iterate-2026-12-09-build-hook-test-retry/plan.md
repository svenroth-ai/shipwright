Goal: The command hook's coarse check reads a large command whole, so it no longer passes a force-push at random
Reason: echo piped into grep -q under pipefail failed the pipe when grep stopped at its first match, so the coarse check passed large commands at random; the hook-text test saw it as a flaky red
Reference: plugins/shipwright-build/scripts/hooks/validate_command.sh
AC item: {"confirmed": false, "decided_by": "code", "files": ["plugins/shipwright-build/scripts/hooks/validate_command.sh"], "kind": "restore", "restores_ac": "FR-01.05.AC09"}
AC decisions: [{"ac": "FR-01.05.AC09", "mode": "auto", "answer": "auto", "kind": "restore", "answered_via": "none", "decided_by": "code", "confirmed": false}]
