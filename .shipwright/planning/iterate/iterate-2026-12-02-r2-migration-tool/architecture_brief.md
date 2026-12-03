# Architecture brief: R2 migration tool

**Problem.** R3 moves the root `shipwright_*` files into `.shipwright/config/` and flips the writers. Someone has to do the move per repo, safely and re-runnably, and be able to undo it. Without a tool written, tested and documented first, R3 would have to invent the mover while flipping the writers.

**Decision under review.** A one-off tool `migrate_root_files.py` (plan, gates and apply split into three small modules). It is a dry run by default. A real run needs a flip version, a plugin at or past it, no ignore rule hiding a new path, the operator's statement that readers and writers are on the dual-read version and writes are stopped, and no active iterate run or second worktree. It moves per file (`git mv` or rename), never overwrites, moves the run config after every other file and leaves a pointer stub at the root, created last and staged. `--reverse` undoes it under the same gates. `@imports` in CLAUDE.md and AGENTS.md change only with `--rewrite-imports`.

**Alternatives.**
1. Let R3's writers migrate lazily on first write: rejected, a half-moved repo would run mixed for weeks and two copies are a loud error in the resolver.
2. A fully automatic migration inside the plugin upgrade: rejected, the per-repo gate (teammates, CI and WebUI on older plugins) cannot be seen by the tool; the operator states it.
3. No reverse: rejected, BRIEF 4.6 requires a way back while the supported-version window is open.

**Question for the reviewer.** Is "dry run by default plus an explicit operator statement" the right guard for a move that older plugins on other machines cannot see, and is anything the tool does irreversible by `--reverse`?
