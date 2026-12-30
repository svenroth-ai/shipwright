Goal: After a plugin update the session-start repair brings plugins and shared scripts to the installed release.
Reason: Trees that are complete but old were never refreshed, so new and old code ran together and fixes could fail to arrive (issue 1364).
Reference: https://github.com/svenroth-ai/shipwright/issues/1364
AC item: {"confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given the installed plugins have been updated to a newer release, when the next session starts, then the shared scripts and the plugin copies and links that plugins use to reach each other are brought to that same release.", "owner_fr": "FR-01.24"}
AC decisions: [{"ac": "FR-01.24.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
