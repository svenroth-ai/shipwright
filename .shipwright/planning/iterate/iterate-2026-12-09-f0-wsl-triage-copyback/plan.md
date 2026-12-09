Goal: A card the WSL F0 run files into the tracked triage log reaches the Windows working tree
Reason: copy_back returned only untracked files, so lines appended to the tracked triage log in the WSL worktree were lost while F0 reported them as committed
Reference: scripts/f0_wsl_results.py
AC item: {"confirmed": false, "decided_by": "code", "files": ["scripts/f0_wsl_results.py"], "kind": "add", "new_text": "Given a local test run of this repository is certified in its Linux mirror and files a follow-up card in the tracked triage log there, when the run's results are copied back to the Windows working tree, then that card is appended to the triage log in the working tree, so it ships with the change, and entries already in the log are neither replaced nor duplicated.", "owner_fr": "FR-01.11"}
AC decisions: [{"ac": "FR-01.11.new", "mode": "auto", "answer": "auto", "kind": "add", "answered_via": "none", "decided_by": "code", "confirmed": false}]
