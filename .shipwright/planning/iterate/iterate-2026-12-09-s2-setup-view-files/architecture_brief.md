# Architecture Brief S2

Problem: a sibling repository's self-test assumes the two local view files stay tracked, while Shipwright's worktree setup stages their removal when the repo's own committed .gitignore covers them. Shipwright side must not drift silently.

Options:
1. Add one behavioural test on the Shipwright side pinning "staged set equals the view files the committed .gitignore covers".
2. Do nothing on this side; rely on the existing tests of untrack_local_views.
3. Add a cross-repo contract file both repos read.

Adds nothing permanent beyond a test.
