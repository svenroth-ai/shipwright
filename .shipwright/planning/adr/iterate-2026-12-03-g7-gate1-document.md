# Gate-1 document and the decisions file

Campaign dfp-generator, unit G7. Spec: the unit spec and brief section G7. Complexity medium.

## Decision

`conversion_report.py gate1` renders one plain-language markdown document from T0's four outputs (`inventory.json`, `coverage.json`, `pins.json`, `weight.json`), the requirements text and the findings file; `conversion_report.py decisions` validates the operator's one answers file. Logic lives in three new library modules (`conversion_gate1`, `conversion_gate1_text`, `conversion_decisions`); the CLI is a thin wrapper next to `conversion_tools.py`.

## Decision: the weight list and its ids

The weight list is the entries of `weight.json` that carry no anchor, sorted by entry id and numbered `W-01`, `W-02`, ... Shared entries get a row too (so every gate shows up with an anchor or as a row, brief section 3) but are keep-only. After gate 1 the decisions file resolves ids; rows found later take the next free number. The file carries a fingerprint of T0's outputs and findings, and `resolve` gives one outcome per answer for G8/G9. Every answer repeats its `entry` id, so a renumbered list (T0 re-run) is caught instead of silently answering the wrong gate. A hook, or a gate tied to a hook, offers `keep` only (`removable` from the G5 inventory is the single source).

## Decision: what an answer is

An intent per id, never a delta: findings answer `take along | later | no`; a weight row answers an `action` (`keep` = keep and write the promise, `remove`, or `remove_conditional` = "remove, conditional on Tp test <id>", which names the planned test in `tp_test`) and an `intent` in the same scheme. Nothing in code can tell that a gate only re-checks what a promise test proves, so the conditional option is offered on every removable row and the operator chooses. Five yes/no approvals cover the truth table, the pins, the promise list, the model-run budget and the canary. A `no` is valid input and reported (`all_approved`); what it stops is `extend`'s decision (G8).

## Decision: the P19 count at gate 1

Promise tests do not exist before gate 1, so "fewer than half" is counted over the criteria that a test names today (`covers` marker), and the document says so. The count is advisory text for the operator, not a gate.

## Decision: plain language as a checked property

Internal shorthand (unit names, test levels, rule ids, "trace", "delta", "oracle", ...) is forbidden in the document body; the terms the document does use (gate, hook, pin, canary, ...) are explained in a closing glossary section built from the terms the body uses. `plain_language_problems` is the check, run in a test on a rendered fixture document, with tamper cases. It cannot judge data copied from the plugin (finding titles, section names); that is a stated limit.

## Alternatives rejected

An interactive question loop (answers die with the session; the gate can be open for days); answers written into the markdown and parsed back (fragile, and the model would interpret them); inferring "conditional" rows in code (no honest signal exists).

## Documented follow-ups

- The decisions file is the operator's confirmation and must not be written by an agent; code cannot tell, so G8 must refuse an agent-written file (no constitution rule exists yet; to be decided before G8).
- G9 recomputes removability and the enforcement baseline; `removable` in weight.json is not permission.
- The T0 folder rule is duplicated in the shared tool and the iterate plugin; one test in the iterate root pins them together.
- No ceiling on model runs; promise list read from the requirements text, not a T0 plain-words list; pins not separated by recorded decision.

## Review dispositions (final cascade)

- External plan, architecture and code reviews: findings applied in code in the earlier rounds (see the code commits); the last external code round was answered before the final head.
- Final doubt review (2680dfd), two medium doubts, answered here and documented, not changed in code:
  1. The fingerprint covers files the campaign edits after gate 1 (disposition lines, weight.json, criteria wording). Intended: `decisions` is read once, at gate time, by G8's `extend`, which must record the resolved outcomes; G9 reads that record, not the live command. G8 must carry this as an AC.
  2. Step 5 of the gate-hold reference assumes the campaign worktree holds T0's merged outputs. Not proven by this unit: it fails loud (exit 2, "T0 has not produced its outputs") if not. G8 or the orchestrator must sync the worktree to merged main before step 5, and must keep decisions.json (it is untracked there) until `extend` has read it.
- Review cap: the runner may spawn each reviewer type three times. The final code head 2680dfd was reviewed by doubt only; code was last reviewed at 874784f and spec at cd1da89. The changes since are small fixes answering those reviews; 3f-bis should re-run both.

## Follow-ups recorded after the orchestrator's final review (not fixed here)

- Pins that encode recorded decisions are not separated from other pins: needs a field in T0's pins.json (follow-up for T0/G8).
- The P19 "fewer than half" count uses criteria that a test marker names, not passing tests.
- `weight_rows(report, known)`: G8/G9 must report rows that disappear and refuse two ids for one entry.
- Disposition lines written after gate 1 change the findings fingerprint, so G8 must read `decisions` ONCE at gate time and record the result.
- Fixed in the final code commit: the document and the answers share a printed check code; findings files with W-nn rows, repeated answer keys and wrong-shaped T0 outputs are refused; --out also protects the definition and any .json (any case) in the T0 folder; pipes and newlines in truth-table cells; UTF-8 on stdout/stderr when run as a script.
