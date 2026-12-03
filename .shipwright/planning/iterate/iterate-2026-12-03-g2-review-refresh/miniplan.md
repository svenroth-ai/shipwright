# Mini-plan G2: per-review state after a squash or merge, and the record helper (medium)

Goal: `review_attestation` returns the state of each of spec, code and doubt (`current | stale | missing`) without changing the attestation rule; a new `review_refresh.py` reports them with the stale files, an evidence line for a squash, and the exact `record_review_pass.py` line; its `commit` command writes only `reviews.json` and prints the attestation result against a temporary commit object.

Work:
1. `shared/scripts/lib/review_attestation.py`: split `attest` into `_load_reviews`, `_pass_problem`, `_doubt_state`; `attest` keeps its answers and reason texts; new `review_states` returns all three states.
2. `shared/scripts/lib/review_refresh.py` (new): `refresh_report` (state, reason, files, evidence, record command) and `temp_commit` (temporary index, dangling commit, no ref moves).
3. `shared/scripts/tools/review_refresh.py` (new): `refresh` and `commit [--write]` (`--write` = `git commit --only` of the record, hooks run).
4. Fixture-repo tests: squash, docs-only merge of main, code change after review, missing row, nothing changed; each asserts agreement with `review_attested.py`; `commit` moves no ref, `--write` commits only the record.
5. AC75 (adopted spec), decision drop, changelog drop.

Decisions: the rule is untouched (docs still count as code, a squash still reads stale); the report decides nothing (P4). The squash evidence is "no code file differs between the reviewed commit and head" because the record commit sits above the reviewed commit, so full tree equality never holds in a real unit.
Risk: the refactor drifting from the old answers (the existing attestation tests pin every reason text); the temporary index touching the real one (test asserts HEAD and status unchanged).

Revision after the external plan review (folded in):
- Evidence: exact tree equality says "identical"; code files equal but non-code paths differ says so and counts the differing paths; a descendant head (merge, later change) gets no squash line, and a test pins that for the docs-only merge. The line states what the comparison establishes; it never calls a head current.
- One shared per-review evaluator feeds both `attest` and `review_states`; a fixture with spec stale and code and doubt missing checks all three states and that `attest` names the first reason.
- `commit` (preview) uses a temporary index and a dangling commit only; `--write` is a separate real commit of the record via `git commit --only` (hooks run; a refusing hook leaves the record staged and the error printed). The preview test runs with an unrelated staged file and asserts HEAD, status and the candidate tree.
- Printed record lines are POSIX-shell quoted per argument (test with a path holding spaces and a semicolon).
- Rejected: folding `refresh` into `review_attested.py` (the brief names a `refresh` report and a `commit`; the attested tool keeps its one-line contract that 3f-bis parses).
