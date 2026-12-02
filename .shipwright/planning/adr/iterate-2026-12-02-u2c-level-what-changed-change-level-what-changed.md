# Change level by code and "what changed for you"

Campaign intent-pyramid, unit U2c (brief rev 11 sections 4, 6a, 9). Run `iterate-2026-12-02-u2c-level-what-changed`.

## Decision

Code, not the agent, decides what level a change touched and what the person is told afterwards.

- **Level** (`lib/intent_change_level.py`, `tools/intent_change_report.py level`): from the diff of `intent.md` (base ref to working tree) and the changed `spec.md` paths: `none` < `fr_ac` < `cap_scn` < `intent`, highest wins. Elements are matched by id; a change is a different id, name or text (`element_hash`), so a status flip alone is no change. The changed elements that still exist are `needs_question` (an element added as `assumption` needs none), removed ones are `removed`. No `intent.md` on either side: `intent_md: "not applicable (no intent declared)"`, level from the specs alone, nothing fails.
- **Block** (`lib/intent_what_changed.py`, `... block`): 1 to 3 lines from the spec-impact record and the FR table titles, never AC text. `spec_impact: none` (and no human element moved) is one line even if the record lists FRs; FRs get a capability header and one sentence each (added / changed / removed); a CAP/SCN/intent change ends in the page link and "Needs your confirmation". Printed text is stripped of control characters.
- **F11** (`evaluate_change` in `intent_confirmation_rule.py`, wired in `check_intent_confirmation`): `evaluate` already holds a still-`confirmed` element to its record. New: an element `confirmed` at the merge-base that is now reworded, demoted (same text, no longer confirmed) or removed needs the LATEST record of this branch (verified or not, the later answer wins) to say so: an accept of the new text for a rewording, a verified reject of the text for a demotion (an accept would confirm it again), a verified multi-select `select` that unticked a non-goal candidate (hash of the removed text) for a removal; deleting the file removes every element; an unparseable merge-base `intent.md` is "cannot verify". A demotion needs a record too, otherwise two branches (demote, then reword) would launder a confirmed text. Inherited follow-ups done: the message names a gitignored record file, and a git read failure on records or on the merge-base `intent.md` is "cannot verify", never "not in the commit".
- Prompts: `references/change-level.md`, one line each in path-a/path-b, an unconditional block row in `F12.md`.

## Honest limits

- Repos without `origin` (`git remote` prints nothing): F11 takes the local `main`/`master` as the trunk (a commit made directly on it is compared with its parent; a root commit has no base). With no base at all "not applicable" comes from HISTORY: only a repo that never had `intent.md` or a record file is green; otherwise it is red (a root commit is judged by its own content). With a remote and no corroborated trunk it stays "cannot verify". F12 with no intent.md and an unresolvable base prints "not applicable" (exit 0).

- No dialog exists for removing a confirmed capability, scenario or intent text, so F11 keeps that red (only a non-goal can be unticked). U2b may add one.
- The hook records into the session cwd's tree, not the run's worktree (inherited, NOT fixed here: the hook change needs a live dialog to verify, Stop 2). F11 fails closed and its message names the cause.
- The block reads the diff from the working tree: run `level` after the build and before the F6 commit (the question must be answered before the commit) and `block` before the merge, with the run's merge-base as `--base-ref`.
- A record file copied under a new name from older history looks new, and `ts` ordering is a string compare: tamper-evident, not tamper-proof (U2a1 scope). The project root must be the repository root (git paths).
- F11 reads the merge-base record files a second time on the intent path (skipped when the branch touches neither file).

## Review dispositions

External plan review (GLM, GPT: both revise): worktree resolution deferred (above); deletion of the whole file closed (tested); reword-with-same-status is already red through the hash rule; element identity is the id (a CAP's name is part of the hash); mixed levels and several ids covered by fixtures; unresolved FR titles print "title not found". Architecture review: both approve (low: the runner reference page kept, the wiring needs it). Internal arms (opus): architecture-internal revise (base computed in code from the merge-base: yes; deletion as removal: done; classified level is the authority: the block takes the level from the same code; AC wording: written pre-build); plan review high finding fixed (an accept of the old text or a reject no longer backs a change), git failure on the merge-base fixed, `spec_impact: none` one-line rule fixed, spec discovery limited to the planning folder, CAP id by regex, control characters stripped. Cascade (opus): spec-reviewer round 1 REJECT (no page link on the F12 path: the tool now renders the read page and prints its path), round 2 PASS. Code review: test file over the 300-line cap (split in two), level run moved to after the build, inline event JSON accepted, later contrary record wins, control characters stripped everywhere, git timeout is a refusal, `affected_frs` must be a list. Doubt review: an edit or a multi-select with free text no longer backs a removal, removal needs a non-goal id and the hash of the removed text, a demotion needs a record, an unparseable merge-base is cannot-verify, the "nothing changed" line notes a changed spec file. Deferred: sharing the merge-base read with `intent_confirm_question.py` (two small readers stay; a shared helper would touch U2a2 code). Not done: a full real-git end-to-end smoke test (git is faked, like the question builder's tests), batching the record reads, `ts` parsing.

## Confidence calibration

Probes: record round trip through the recorder's own `build_records` and `append_records` (accept of old text, reject, accept of new text, unticked candidate, free text), deletion of the file, unreadable merge-base. One finding (an accept-of-old backing a rewording) fixed, then two probes clean: asymptote reached for the F11 boundary. Edge cases not probed: real git (quotepath names), a rebase that moves the merge-base.

## Test cost (campaign rule)

Three files, `test_intent_change_level.py`, `test_intent_change_rule.py` (in-process, git faked) and `test_intent_change_git.py` (5 real-git cases in tmp repos, a handful of git subprocesses each, about 10 s together on this Windows host): about 40 cases in all; the in-process cases take under 5 s warm (about 40 s the first time with `uv run` start-up); no new always-on suite. It runs when `shared/**` is reached; WSL F0 time is stated in the PR.

## Self-Review

1. Spec Compliance: pass. 2. Error Handling: pass. 3. Security Basics: pass. 4. Test Quality: pass. 5. Performance Basics: pass. 6. Naming and Structure: pass. 7. Affected Boundaries: pass (classifier output to the question builder; F11 to recorder round trip proven in tests).
