Goal: A reviewer that answers through SubagentHandback leaves a salvage candidate, and a second iterate in one session no longer hides the first run's worktree from the salvage hook.
Reason: The salvage hook read only last_assistant_message and the per-session pointer is last-writer-wins, so verdicts delivered by handback were lost in the webui promise-fixes campaign.
Reference: branch iterate/review-handback-and-pointer
