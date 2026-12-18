# Architecture Brief: review handback salvage and per-run pointer

## The problem
A reviewer that delivers its verdict through the handback tool leaves nothing for the salvage hook to save, and a second iterate in one session overwrites the first run's pointer, so the hook cannot find the first run's worktree.

## What would newly, permanently exist
One small module (`lib/run_pointer_by_run.py`) and one file per run under `.shipwright/iterate_active/by_run/`.

## Options
- A: also read the handback message in the hook; write a per-run pointer copy used only by the hook.
- B: make the session pointer itself hold a list of runs and update every consumer.
- C: key the session pointer by session and run id.
