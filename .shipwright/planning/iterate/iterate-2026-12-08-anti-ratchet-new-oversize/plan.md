Goal: The commit hook and the CI size check refuse a file a change newly pushes over the limit without a baseline entry
Reason: 13 over-long files reached main unlisted (compliance finding H1)
Reference: .shipwright/planning/iterate/2026-12-08-anti-ratchet-new-oversize-miniplan.md
AC item: {"confirmed": false, "decided_by": "code", "files": [".github/workflows/bloat-check.yml", "shared/scripts/hooks/anti_ratchet_check.py"], "kind": "add", "new_text": "Given a change that makes a file longer than the project's size limit for the first time without listing it as an accepted exception, when the change is committed with the Shipwright commit check installed or is proposed for merge, then it is refused and the file is named; a file that was already too long and unlisted before the change is not held against it.", "owner_fr": "FR-01.17"}
AC decisions: [{"ac": "FR-01.17.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
