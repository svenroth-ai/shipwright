# Reviewers decide waiting doc notes at a release

Run `iterate-2026-12-07-b1b-note-panel`, campaign agent-docs unit B1b. Follows B1 (routing records).

## Decision

`release.py aggregate` runs `judge_doc_notes.py` before routing, on a real run with waiting notes. Independent
reviewers without tools answer keep or delete per note and flag constitution changes. Code decides:

- all keep: B1 answer `rule` (the note's own words, no model text), `answered_by: reviewers`
- all delete: B1 answer `delete`
- constitution flag, split, or a note that must not be sent: left for the operator
- a missing, failed or off-schema answer: left for the next release

Reviewers: Claude CLI, the configured GPT route, GLM over OpenRouter. A second Claude call stands in for one outside
model that is not set up; two Claude calls when none is. A review gateway cannot be called, so nothing is decided.

## Judgement calls

- The internal voice is the tool-less Claude CLI leg, not an agent definition: the release is a script, and
  `panel-voice` cannot be spawned today.
- A code check runs before any model, on an NFKC copy without format characters: links; wording that overrides
  instructions, names a verdict, the constitution or the other notes, or skips a safeguard; and these commands only:
  `rm -r/-f`, `--no-verify`, `sudo`, `chmod 777`, `git push --force/-f`, `reset --hard`, `git clean -f`,
  `Remove-Item -Recurse`, `del/rmdir /s`, `DROP`/`TRUNCATE`, `curl`, `wget`, `iwr`, `irm`, `iex`, a pipe into a
  shell, `powershell -enc`. A note with an invisible character (soft hyphen aside) is held back too. Such a note goes
  to the operator and is sent to nobody. It is a net, not a guarantee.
- Codex runs with tool features and web search off, from an empty directory with a scrubbed environment. An attempted
  tool call shows only in its log, so the event stream and the log are both checked.
- Release notices carry counts and note file names, never note text: the release agent has tools.
- A release leaves one line per applied note in `routing/decided.jsonl`, because the note and its record are removed.
- Batches of five; a constitution flag on any note holds back every other verdict of its batch.
- 330 s reviewer budget inside a 400 s limit, so the release call keeps headroom in one 600 s shell call.

## Review findings

Internal architecture review: medium, no reject. Internal plan review: high. External plan review: both revise.
External architecture review: both approve. External code review: GLM approve, GPT revise.

Accepted and fixed from the code review:

- one outside model decided with two votes: a second Claude call now joins
- a gateway fell back to Claude only: it now decides nothing
- each request carried the rules of every waiting target: now only those of its batch
- notices counted answers instead of applied notes
- an index-based test assertion

Rejected with reason:

- `golden.lock.json` not updated: the freeze contract pins the old hash and records the change in
  `approved_deltas.json`; the freeze check passes
- missing pipeline docs: they are in the change, the reviewed diff covered code only
- a failed record write re-asks the note: cost only, nothing is applied twice
- an unreadable routing record is only reported: B1 owns the record format and the release notice names it
- escalating to the operator after repeated failures, or capping rules per release: the unit spec says retry and
  names no cap

## Internal code and doubt review (fix round)

One high finding and several medium ones, all fixed: no committed trace of what reviewers did; too little time headroom;
one note able to steer its neighbours; two identical Claude calls; invisible characters; a narrow command net; and the
low ones on asking when a voice cannot answer, uncounted skipped notes and the preview ignoring the switch.

Not done: killing the whole process tree of a CLI voice on timeout (no existing helper takes the input and environment
the call needs, and the Claude call lives in the shared review leg), and the private-name imports and duplicate helper
noted as low.

## Known limits

- Two Claude calls are one model sampled twice. Reverse order lowers, and does not remove, the shared bias; a batch of
  one note has no order to change.
- The code net does not catch paraphrases, other commands or look-alike letters from other alphabets.
- CLI flags and agent behaviour were verified by probes (Claude CLI 2.1.337, codex-cli 0.171.0), not against current
  documentation: the fetch agent is not allowed from a runner.
- A new Codex start notice would discard its answers, which leaves notes undecided.
- Whether a user-level Codex instruction file reaches the voice was not verified.
- Without a usable Claude CLI every note stays undecided, with the reason named.
- Notes in one batch can influence each other's verdicts; two Claude calls are correlated.

## Self-review

All seven items pass: spec compliance, error handling, security basics, test quality, performance basics, naming and
structure, affected boundaries.

## Confidence Calibration

Probes with a finding, each fixed and probed again:

- Codex with only the basic switches still offered sub-agent tools
- a real run flagged an ordinary rule as a constitution change
- a project config saved with a byte order mark lost `doc_note_panel.external: false`

Last probes, no finding: the same config with the mark (two Claude voices), and a real run of the tool in two-Claude
mode. Earlier: a copy of this repository's inbox through judging and routing (23 notes, nothing applied twice), and a
real three-voice run on two synthetic notes.

Not probed: a real release on a customer project, the direct OpenAI route, and a hanging Claude CLI on Windows.
