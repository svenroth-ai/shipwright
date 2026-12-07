# Release routes the doc inbox instead of folding notes into the agent docs

Run: iterate-2026-12-07-b1-inbox-routing. Campaign agent-docs, unit B1.

## Decision

`decision-drops/bullets/` is an inbox. A release proposes `rule | check | delete | constitution` per waiting note in
`decision-drops/routing/<note name>.json` and applies only answered records. The history lists
(`## Architecture Updates`, `## Convention Updates`, `## Learnings`) are closed: no code writes a dated bullet into
them and the F11 shape check refuses a new one.

## Judgement calls the operator may overrule

- A release never edits a constitution file. `constitution` writes the rule into the doc marked
  `(pending constitution change: card X)` and files a card.
- No SKILL.md step asks about waiting notes (frozen). An attended release prints a notice naming
  `route_bullets.py --list`; answers come from that CLI.
- The four new acceptance criteria are under FR-01.11 (AC117 to AC120). Two of them describe the release and belong
  to FR-01.09, whose criteria are tied to the frozen changelog promise list; moving them there needs operator words.
- `write_decision_log.py` no longer exits non-zero when only the note failed: it warns "ADR-NNN IS recorded".

## Integration points checked and left unchanged

`gitattributes_union` and the adopt `gitattributes_scaffolder` (union merge of the two docs stays useful for the
remaining sections), `render_architecture_rules` (its anchor is untouched; `## Rules` is created before the history
lists and never inside the generated block or `## Imported from`), `check_agent_doc_budget` (per-entry, so waiting
notes add no total).

## Known limits

- An installed changelog plugin older than this change still folds notes at release. The shape check is forward-only
  against the merge-base, so bullets such a release adds on the trunk are not reported later.
- Build, test and deploy have no F11: a hand-written line there is caught only by a later full-corpus run.
- A release applies only answered notes and answers nothing itself. An unattended release therefore applies answers
  given earlier, and nothing proves that an answer came from a human (`--answer` is refused inside a campaign unit
  only, and a record is a plain file).
- `merge=union` on the two docs can duplicate a rule line silently when two releases apply notes on two branches.
- An older installed changelog plugin's `release_verify` reads `decision-drops/routing/*.json` as unconsumed
  decision drops and fails.
- A card routed to the local outbox is named in the committed doc line before it is delivered.
- A triage append between aggregate and commit is carried into the release commit.
- Invisible characters outside the refused set (zero-width space, Unicode tag characters) can sit in a note.
- The shape check counts dated lines per section and date: removing one old line and adding another with the same
  date passes.

## Self-Review

All seven checklist items pass (`self-review-payload.json` of the run). Item 7: inbox note and routing record were
round-tripped on a copy of this repository's inbox.

## Confidence Calibration

Probes: (1) read-only routing of this repository's real inbox, 21 notes, no warnings; (2) copy of the real docs and
inbox, all 21 answered `rule`, applied once, second run applies nothing, line endings kept; (3) a record edited by
hand with BOM and CRLF and non-ASCII text, applied; (4) an answer of the wrong type, kept and warned. No findings.
Not probed: two releases running at the same time on two machines (they meet as a normal git conflict on the docs).

## Internal Architecture Review

Severity medium, no reject. Accepted: answers outside `bullets/`, bounded disposal record, release notice and reworded
backlog warning, HTML comment marks refused, shape error names the old-plugin cause. Partly: it proposed rule/delete
only with constitution by hand; `check` and `constitution` stay as marked rule plus card because the brief is binding.

## Internal Plan Review

| Finding | Disposition |
|---|---|
| Card written before the commit trips `unrelated_changes` | fixed: the card file joins the release pathspec; tested on a real repo |
| `bullets_failed` exit path | fixed: removed, routing only warns |
| One shared decisions file conflicts between branches | fixed: one record file per note |
| Shape/budget checks would read waiting notes as doc entries | closed-list check reads the doc file only; tested with 41 waiting notes |
| Retry idempotency | fixed: exact-line dedup, card dedup by note name; tested |
| Lock and temp files committed | fixed: lock under `.shipwright/locks/`, `*.tmp` removed by the routing |
| An agent can answer | `--answer` refused inside a campaign unit; a committed-answer requirement rejected (friction) |
| Golden traces / change item | traces unchanged (golden scenarios have no notes); no existing AC covered folding, so all four are `add` |
| `## Rules` placement | fixed and tested |
| Old plugin caches | recorded under Known limits |
| Stale texts, unbounded inbox | texts fixed; no gate depends on the count |
| Key for an empty run id | the note is keyed `ADR-NNN` |

## External Plan Review

glm revise, openai revise. Accepted: lock, HTML comment refusal, disposal cleanup, CLI answer flow, merge-base
baseline, integration points recorded, learnings go to conventions.md, retry test. Rejected: backup of a damaged record
(it is never rewritten), normalised rule dedup, deleting the `fold_bullets.py` alias (a frozen reference names it), a
constitution edit path, extra approval binding.

## Architecture Review

glm approve, openai revise. Rejected: answers inside the note files (the WebUI parses a note as one line), no line in
the doc for `check` (brief binding). Accepted: surface the waiting count.

## External Code Review

glm revise, openai revise.

| Finding | Disposition |
|---|---|
| Routing behaviour untested | rejected in part: the behaviour tests were outside the diff sent; added a real-routing release pathspec test |
| `## Learnings` dates not parsed | rejected: verified by test |
| `write_doc_bullet` flags / `pending(target)` signature | rejected: both exist |
| WebUI not changed | other repository; its pending panel reads the unchanged note files |
| Doc absent at base skips the check; duplicate anchor passes | fixed |
| Malformed routing line aborts the release | fixed |
| Card path lost after a crash; uncommitted card file | fixed: derived from git on every run |
| Record write failure listed the note as waiting | fixed |
| Fallback note not counted in the same release | fixed: routing runs after the decision drops |
| Cancel after aggregation | rejected: cancel exists only at the preview, which writes nothing |

## Fix round after the orchestrator's review

Fixed, each with a test (`shared/tests/test_doc_inbox_hardening.py`, `test_release_doc_inbox.py`): base reads
resolve from the project folder and tell an absent file from a failing git (`lib/git_blob.py`, used by the routing
and both doc gates); C0/C1 controls, bidi controls and the BOM are refused in notes and rule text and written out
when printed (a TAB becomes a space; soft hyphen and zero-width characters pass);
a reworded dated line is not new; the record says applied before the note is removed, an answered record is not
overwritten by a release, routing warnings appear as release notices; no card before the doc was read; a rule
cannot be aimed at an imported or update section; the full-corpus cutoff is 2026-12-14; a record write that fails
after the doc was written is reported as applied and finished by the next release.

The reflection step in the build, test and deploy SKILL.md now names `write_doc_bullet.py` (operator approval of
2026-12-07, relayed by the campaign orchestrator). The changelog SKILL.md is unchanged. Who decides about waiting
notes at a release is separate work.
