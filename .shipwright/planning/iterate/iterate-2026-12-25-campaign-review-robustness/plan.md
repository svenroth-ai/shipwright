Goal: Campaign units get reviewed and can recover from a stuck reviewer reply
Reason: GitHub issue 1345 items 1 and 2: ignored unit spec blocked the review, a replaced pass blocked the unit
Reference: #1345
AC item: {"confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given a campaign unit whose specification lives in a folder git ignores, when its reviews are prepared, then that specification is committed with the unit and the reviewers check the change against it.", "owner_fr": "FR-01.29"}
AC item: {"confirmed": false, "decided_by": "code", "kind": "add", "new_text": "Given a saved reviewer reply that carries no readable verdict, when a person sets it aside in their own terminal with a reason, then the unit continues with the reply and the reason on record, and a readable approval or rejection can never be set aside.", "owner_fr": "FR-01.29"}
AC decisions: [{"ac": "FR-01.29.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}, {"ac": "FR-01.29.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
