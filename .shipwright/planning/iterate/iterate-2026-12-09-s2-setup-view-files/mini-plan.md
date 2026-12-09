# Mini-plan S2: pin the worktree-setup removal of the two local views

Goal: the Shipwright side gets only a pinning test (the stale side is in the WebUI repo, out of scope). No production code change.

Change: one parametrized test in shared/tests/test_local_views.py, driving run_canon_and_outbox_sweeps (the real setup entry point) on a real git repo with a real worktree. Cases: committed .gitignore covers both views / only handoff / only inbox / none. Assertion: the set of staged "D" paths among the two views equals the set of views the committed .gitignore covers; every file stays on disk.

Red-before: this criterion pins existing, correct behaviour (decision 6c-6), so it is green on main; it fails on a mutation where setup stages under other conditions (local exclude, self-healed uncommitted block, blanket removal). I verify that with a mutation run.

Tests: run test_local_views*.py; ruff. Docs: no gate or config read by F11 changes, so hooks-and-pipeline.md needs no edit.
