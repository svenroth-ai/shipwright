Goal: add the stateful scenarios (active iterate, armed gate, slash command, review transcript) to the hook matrix and the probe, and flip the probe scope off idle
Reason: R3 requires more than idle; the hooks that read these states touch the moved files in a real session (BRIEF 16(a))
Reference: campaign root-files-into-config, R1e-2b (BRIEF 16/17)
Catalog gap: FR-01.11
AC1: the matrix runs each distinct hook in each state it concerns (same no-harm rules). AC2: the state is applied to the migrated fixture and to the legacy control. AC3: non-vacuity tests (armed gate denies, slash prompt arms, transcript salvaged or not, iterate state has worktree and pointer). AC4: the probe runs the states and reports a scope that names them.
Decisions: states are applied AFTER the copy; a state goes only to the events it concerns; worktree harm counts; scope derives from executed states; a state that cannot be built is an error.
