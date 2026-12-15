---
name: shipwright-intent-confirm
description: "Confirm the open elements of .shipwright/planning/intent.md in one step from any open session: shows only the elements still marked assumption, takes the answer, lets the confirmation hook record it, sets confirmed and delivers the PR, with no separate iterate.\nTRIGGER when: the user asks to confirm intent elements, approve open assumptions of the intent, 'Intent bestätigen', 'offene Intent-Elemente bestätigen', 'intent confirm'.\nDO NOT TRIGGER for changing intent text or adding elements (that is /shipwright-iterate, new elements stay assumption) or for a change question about a confirmed element inside an iterate run (iterate references/change-level.md)."
license: MIT
compatibility: Requires uv (Python 3.11+), git and gh, a project with .shipwright/planning/intent.md on its default branch; not available under Codex (no AskUserQuestion hook)
---

# Confirm intent (one command, any session)

Code does the work; you pass questions through and read the JSON. Never write `.shipwright/intent-confirmations.d/` or set `confirmed` yourself (constitution `never-intent-self-confirm`): only the hook writes the record, only `deliver` flips the status.

`{session_id}` is the `SHIPWRIGHT_SESSION_ID` of this session (SessionStart context). `{shared_root}` is the shared scripts root of the installed plugins.

1. **Prepare.** Gives this session its own worktree and run pointer (the recorder writes into the pointer's worktree):

   ```bash
   uv run "{shared_root}/scripts/tools/intent_confirm_run.py" prepare --session-id "{session_id}" --project-root .
   ```

   `ready`: keep `project_root` and `run_id`, continue. `nothing_open`: tell the operator that every element is already confirmed, stop. `refused`: tell the operator the `reason` (usually "finish the other run first"), stop.

2. **Ask only what is open.** Build the dialog and pass its stdout to AskUserQuestion **unchanged** (no rewording, no recommended option, no added questions):

   ```bash
   uv run "{shared_root}/scripts/tools/intent_confirm_question.py" all --open-only --project-root "{project_root}"
   ```

   Stderr says `call N of M`; for each next call run the same command with `--call N --plan <hex6>`. Wait for every answer. An answer other than Accept leaves that element `assumption`; the operator may type a change into Other (an edit confirms nothing).

3. **Deliver.** Writes the confirmed mark, commits only `intent.md` and the records, pushes `iterate/intent-confirm-*`, opens the PR and runs the delivery ladder until MERGED:

   ```bash
   uv run "{shared_root}/scripts/tools/intent_confirm_run.py" deliver --session-id "{session_id}" --project-root "{project_root}" --run-id "{run_id}"
   ```

   `delivered`: report the PR and the confirmed ids. `nothing_confirmed`: nothing was accepted, the worktree is removed, say so. `unresolved`: print the `unresolved` lines and nothing was committed; ask again from step 2 only when a line is about an element that was asked and not accepted. A line such as "confirmed with no recorded confirmation" is about an element the open-only dialog cannot show: stop and tell the operator, never edit the file. `not_delivered`, or `refused` after the commit: report `detail` or `reason` and the PR, do not claim it merged; running `deliver` again resumes from the existing commit (push, the same PR, the delivery ladder) and never removes it. `refused`: report `reason`.

Done only when `deliver` prints `delivered`. Details: `docs/hooks-and-pipeline.md`, "Intent confirmation hook".
