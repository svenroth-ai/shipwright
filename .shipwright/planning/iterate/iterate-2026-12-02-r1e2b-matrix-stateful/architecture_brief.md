# Architecture brief: R1e-2b (the hook matrix runs the project states)

**Problem.** The hook matrix (R1e-1) gives every registered hook an idle migrated project: no running iterate, no armed worktree gate, no review transcript. The hooks that read those states (Stop hooks following the iterate run pointer, the worktree gate, the review-salvage hooks, the slash-command arming) are the ones that touch moved files in a real session. R3 (the flip) must not rest on idle alone; the probe report `scope` is `"idle"` and R3 requires more.

**Decision under review.** A new `hook_matrix_states.py` with five states (`iterate-active`, `gate-armed`, `slash-command`, `review-transcript`, `review-failed`), each given only to the hook events it concerns. A state is applied to a fresh fixture copy (migrated and the legacy control alike) from files and git, never by running a hook under test. The per-PR test runs every distinct hook in every state it concerns with the same no-harm rules; non-vacuity tests prove each state really takes effect (the armed gate denies, the slash prompt arms, a transcript is salvaged or not). The probe runs the states for an older release and reports a `scope` that names them.

**Alternatives.**
1. Keep idle only and rely on R1e-2 per-module tests: rejected, those pin answers of readers; they do not run the real hook with real stdin in the migrated layout, which is what the matrix proves.
2. Arm the state by running the hook (the gate arms itself on a slash prompt): rejected for the probe, an old release hook would then set up the state it is judged on. The marker name rule is duplicated from the gate and a test proves the gate denies with it.
3. A full cross product of every hook with every state: rejected, a state is only given to the events it concerns (about 130 runs, not 1000).

**Question for the reviewer.** Is hand-built state (duplicating the gate marker name rule) a fair price for a probe that must not depend on the code under test, or should the states be built by the hooks themselves?
