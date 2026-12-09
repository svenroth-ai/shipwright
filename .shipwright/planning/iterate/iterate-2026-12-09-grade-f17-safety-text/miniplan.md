# Mini-plan: grade F-17 safety text

1. `collect_git_history` / `collect_all` (compliance) take an optional `git_runner`; default unchanged. The grade passes `run_git` with the 4 MB log cap.
2. `grade.py --format json` strips control characters from every string (`sanitize.strip_tree`), shape unchanged.
3. SKILL.md and safety.md (and the git_exec header) say what now holds; the "one call outside the runner" sentence goes.
4. FR-01.18 AC01 gets one sentence; promise_list.json sentence+hash and the T0 trace follow; FINDINGS F-17 disposition closed.
5. Tests tagged FR-01.18/AC01: runner and cap on the reader's log, JSON strip with a hostile model, strip_tree, both texts; compliance tests for the injected runner.

Alternative considered: narrow the sentences only (rejected: the code change is small, additive and tested).
Risk: a changed signature in compliance collectors; mitigated by keyword-only/optional default and the existing compliance tests.
