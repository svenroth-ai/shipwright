Goal: Let a finding-fix wave unit commit the refreshed registered export of its own plugin's promise list.
Reason: The conversion check requires the export to match the promise list, while the wave checker refused every write of it, so a fix that changes a criterion could not pass both.
Reference: dfp-grade unit Wf-F-01
Affected ACs: FR-01.11.AC137
AC item: {"ac": "AC137", "confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given a fix-wave unit of a plugin conversion campaign that changes what the converted plugin promises, when the wave checker runs, then it accepts the rewritten export of that plugin's own promise list among the first unit's results as long as the committed export is exactly what the committed promise list produces, and it still refuses an export that differs, an export registered for another plugin and every other file there that it refused before.", "owner_fr": "FR-01.11"}
AC decisions: [{"ac": "AC137", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
