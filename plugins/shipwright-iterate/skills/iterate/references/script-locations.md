# Where the scripts live

Every command in this skill is written `uv run "<root>/<path>.py" ...`. Copy the line as written: the root
placeholder and the directory (`lib/`, `tools/`, `checks/`) are part of the name, and a file name can appear under two directories
(`ac_decision.py` is the command in `shared/scripts/tools/` and a library of the same name in `shared/scripts/lib/`), so
the full path below is the only reliable name. Do not search the plugin cache or another directory for a script; do not guess a flag - the
runnable line, with every flag the script requires, is in the phase file that uses it. A test
(`shared/tests/test_skill_command_contract.py`) reads each of these lines and fails when the script is missing, the
sub-command does not exist or a required flag is absent.

| Root placeholder | Directory |
|---|---|
| `{shared_root}` | `shared/` of the Shipwright checkout (or the installed `shared/` beside the plugins) |
| `{plugin_root}` | the `shipwright-iterate` plugin directory |
| `{maintainer_checkout}` | the Shipwright repository checkout, for `scripts/f0.py` |

Scripts that sessions have looked for in the wrong place:

| Script | Written as | Command line |
|---|---|---|
| `autonomous_loop.py` | `{shared_root}/scripts/lib/autonomous_loop.py` | `init`, `record` in campaign-mode.md |
| `loop_claim.py` | `{shared_root}/scripts/lib/loop_claim.py` | `next-batch`, `mark`, `mark-merged`, `release` in campaign-mode.md |
| `campaign_drain.py` | `{shared_root}/scripts/lib/campaign_drain.py` | `run`, `sweep` in campaign-mode.md |
| `check_campaign_session_lock.py` | `{shared_root}/scripts/checks/check_campaign_session_lock.py` | `touch`, `release` in campaign-mode.md |
| `diff_risk_recheck.py` | `{plugin_root}/scripts/lib/diff_risk_recheck.py` | Step 3.4 in the `sub-iterate-runner` agent |
| `campaign_progress.py` | `{plugin_root}/scripts/tools/campaign_progress.py` | campaign-mode.md |
| `campaign_merge.py` | `{plugin_root}/scripts/tools/campaign_merge.py` | campaign-mode.md |
| `ac_decision.py` | `{shared_root}/scripts/tools/ac_decision.py` | Step 2a in path-a-feature.md |
| `write_plan_stub.py` | `{shared_root}/scripts/tools/write_plan_stub.py` | Step 5 "Freeze" in path-a-feature.md, F5b.md |
| `record_review_pass.py` | `{shared_root}/scripts/tools/record_review_pass.py` | iteration-reviews.md |

`ac_catalog.py` (in `shared/scripts/lib/`) is a library with no command line: sessions never run
it. The catalog is read for you by `ac_decision.py`.
