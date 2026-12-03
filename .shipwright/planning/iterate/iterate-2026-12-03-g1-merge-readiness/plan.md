Goal: Add a merge-readiness verdict (merge, review_red_only, stop) and a thin close for campaign PRs
Reason: dfp-generator G1: step 3g stopped on any red check, including a review-only red
Reference: dfp-generator campaign G1
AC item: {"confirmed": false, "decided_by": "code", "files": ["plugins/shipwright-iterate/scripts/tools/campaign_merge.py"], "kind": "add", "new_text": "Before a campaign pull request is merged, the campaign tool tells the orchestrator in one answer whether it can be merged, whether only the review check is red and the review reasons must be read first, or whether the campaign must stop, and it prints the merge command without ever merging.", "owner_fr": "FR-01.11"}
AC decisions: [{"ac": "FR-01.11.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
