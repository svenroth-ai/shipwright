# Mini-plan: R1e-2b
1. New hook_matrix_states.py (5 states).
2. stdin_for/run_hook/copy_fixture/check_case take a state; the control run applies it too.
3. Per-PR test over (hook, state) plus four non-vacuity tests.
4. Probe runs states, reports scope and per-result state.
5. Docs (hooks-and-pipeline.md), BRIEF 16/17.
Tests: matrix states parametrized; probe scope test; F0 full in WSL.
