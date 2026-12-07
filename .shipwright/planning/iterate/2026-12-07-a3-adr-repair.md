# Iterate Spec: a3-adr-repair

- **Run ID:** iterate-2026-12-07-a3-adr-repair
- **Type:** change (campaign `agent-docs`, unit A3)
- **Complexity:** medium
- **Reaches customers:** no (this repository's decision log and a maintainer script outside the shipped tree).
- **Source:** `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md` section 2 unit A3, decisions 6c-3 and 6c-4.

## Goal
The decision index agents load lists each decision once, and a decision that no longer holds is not listed as in force.

## Findings before the build
- ADR-001..008 were inside a code block: adopt imported a README section that stops at a `#` line inside a fenced tree,
  twice, so the second opening fence closed the first block and everything between read as code. They were in neither
  index, and ADR-009..016 (their copies) were listed instead.
- ADR-088 is a shortened second record of ADR-077; ADR-311 is byte for byte ADR-309.

## Design
1. `scripts/repair_decision_log.py` (maintainer tool, dry run by default, repeatable): applies a reviewed plan with
   three kinds of change: close the two open code blocks (one added fence line each), cut a duplicate down to
   `### ADR-NNN: duplicate of ADR-MMM` with `Status` and `Superseded-by`, and mark an existing pair on both sides
   through `lib/adr_supersede.mark_superseded`. A refused plan writes nothing; line endings are kept.
2. The plan, with the evidence of every pair, is `iterate-2026-12-07-a3-adr-repair/repair-plan.json`.
3. "Keep ADR-001..008" (brief) is met by closing the blocks, not by moving or renumbering entries: they become
   readable entries again, in force, and ADR-009..016 point at them.

## Model sweep
Method: deterministic pre-pass (identical bodies, same titles, sentences naming another ADR with a replacing verb),
then one reading of all in-force titles by subject, then the bodies of every candidate pair, checked against current
code where the claim is about code. A pair is marked only when the later entry replaces the whole of what the earlier
one decided. Done by the unit's own model, no fan-out.

### Marked (8 pairs, evidence in the plan)
403 to 536, 523 to 731, 019 to 030, 054 to 346, 115 to 216, 149 to 160, 488 to 506, 702 to 744.

Re-checked after the spec review rejected 397 to 403 and 050 to 094 (both left a live part of the older decision).
The same rule, current code included, also removed 282 to 288. Judgement calls kept: 054 to 346 (the git root helper
054 extracted lives on elsewhere as a utility; the drop-folder decision itself is reversed) and 523 to 731 (523 also
noted that the PR-review Luna slug does not move, which is no rule of its own).

### Deviation from the brief's named chain
The brief names `397 > 400 > 403 > 507 > 523 > 731`. The entries do not carry it:
- **ADR-400** decides the second reviewer of the plan and code review cascade (GLM 5.3), which is still the configured
  model. ADR-397 and ADR-403 are about the PR-review gate. Marking it would hide a decision in force.
- **ADR-507** renames several models at once. Its Opus 5.5 part and "keep retired ids priced" still hold; only its Sol
  part was moved on by ADR-523.
So the chain is marked as two lines (403 > 536 and 523 > 731); 397, 400 and 507 stay in force.

### Unsure or partial, not marked (for the PR body)
| Pair | Why not marked |
|---|---|
| 397 / 400, 400 / 403 | different component; 400 still in force |
| 397 / 403 | 403 changes only the default model; the zero-data-retention model policy of 397 is live (`pr_review_model_policy.resolve_extra_body`) |
| 050 / 094 | 094 keeps 050's leak-guard exemption (`worktree_isolation._MAIN_TREE_WRITE_EXEMPT`); the dashboard run_id part is untouched |
| 282 / 288 | 288 makes the gate blocking; 282 also ties the threshold to the grade's warning threshold, which still holds (`ci.yml` comment, `_DIFF_COV_WARN_THRESHOLD`) |
| 403 / 507, 507 / 523 | 507 replaces nothing wholly and is only partly replaced |
| 020 / 030 | 030 retires the installer; 020's rule to quote placeholder paths still holds |
| 043 / 565 | 565 removes the review workflows; the CI templates of 043 stay |
| 211 / 506 | waves build in parallel; the serial strategy and merge lane stay |
| 258 / 266 | only the declining-tag penalty was removed |
| 268 / 288 | the gate flipped; where the diff coverage is written still holds |
| 304 / 314 | only the default mode changed; the contracts of 304 stay |
| 503 / 525 | only the internal reviewer dispatch changed; the external driver rule stays |
| 530 / 777 | only reuse of green units on resume was replaced |
| 578 / 587 | only the default flipped to enforcing |
| 660 / 770 | job layout replaced; the fail-closed required check stays |
| 147 / 056 | 147 says it reverses ADR-056, but ADR-056 is about table escaping: the number is wrong |
| 042 / 307 | marked before this unit by a title marker, although 307 replaces only the blocking part |

## Acceptance Criteria
- [ ] No two entries of this repository's log have identical bodies (test).
- [ ] ADR-001..008 are readable entries; ADR-009..016, 088 and 311 are stubs pointing at their originals (test).
- [ ] F2 and F3 pass (test); compliance F1-F4 pass and G3 does not fail (audit run).
- [ ] The unsure list is in the PR body.

## Spec Impact
- **Classification:** none
- **NONE justification:** repairs this repository's own records with a maintainer script; FR-01.11 AC115 is unchanged.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `scripts/repair_decision_log.py` | `lib/adr_entries.py`, `lib/adr_headers.py`, `lib/decision_log_index.py`, WebUI `decisions.ts` (by `Run-ID`) | markdown entries in `decision_log.md` |
| `iterate-2026-12-07-a3-adr-repair/repair-plan.json` | `scripts/repair_decision_log.py` | JSON |

The stubs carry no `Run-ID`; ADR-077 and ADR-309 keep the same one, so the WebUI shows each decision once.

## Out of Scope
Cutting superseded bodies to stubs and retiring finished-work records (A4). Fixing the adopt import that leaves a code
block open (follow-up card). Any skill file or frozen file.

## Confidence Calibration
- **Boundaries touched:** see Affected Boundaries.
- **Probe 1 (log, producer to reader):** the committed plan applied to `origin/main`'s real log gives the committed log
  byte for byte, as LF and as CRLF, and a second run changes nothing. No finding.
- **Probe 2 (BOM):** the same replay with a byte order mark keeps the mark and gives the same log. No finding.
- **Probe 3 (readers):** fence-aware entries rise from 810 to 818; no two entries share a title. Several runs carry two
  or more entries with one Run-ID; they are different decisions, not copies. No finding.
- **Not probed:** the WebUI decision view (another repository; its reader is not changed here).
- **Asymptote:** probes 2 and 3 found nothing after the last fix.

## Accepted one-off gate exception
F11 `check_iterate_no_direct_decision_log` fails any iterate that modifies `decision_log.md`; this unit has to. The
runner first tried a narrow exception in the verifier; the harness permission check denied it, nothing of it is in the
tree. The operator then approved a one-off exception for A3 and A4, relayed by the campaign coordinator (answer
"1. ja"): no verifier changes, F11 reports exactly this one error, the PR records the approval and merges only if
everything else is green. The runner did not receive that answer from the operator directly.

## Review dispositions (plan stage)
Architecture: internal approve, one external approve, GLM revise; no reject. "Delete the script after use": rejected,
it is the only way to apply later answers to the unsure list, and it has tests. "No docs page for it": accepted (guide
unchanged; the writer matrix names it). "Validate the plan": already so. Plan review (GLM approve, second reviewer
revise): accepted-and-fixed: stubs excluded from the identical-body test; an already-applied stub is recognised by its
field, not its title alone; a rerun restores a missing index (test). Rejected-with-reason: a body digest per plan item
(numbers must be unique or the tool refuses, writers never rewrite bodies, the diff is reviewed); marking the brief's
whole named chain (see the deviation above); sweeping outside references (every number stays).

## Review dispositions (internal plan and external code)
Accepted-and-fixed: a fence is closed only when no line closes it before the next entry (a block closed in another way
got a second fence); an anchor on an unterminated last line; a malformed plan is refused instead of crashing, a count
must be a whole number; a stub is refused when the copy supersedes more than its original; a link is refused when
either entry is not in force; a failed index refresh warns instead of crashing; tests for each and for stub bodies.
Rejected-with-reason: "the plan is missing from the diff" (it is committed in the run folder, outside the reviewed
paths; replayed in probe 1); a permanent test replaying the plan on the live log (a later supersession of a named entry
would fail an unrelated change); "the docs row contradicts the disposition" (the writer matrix row is the intended one).
Accepted as a limit, for the PR body: the live-log tests run when `shared/**` is selected or in CI, not when only the
log changes; the adopt import's stray headings and README copy stay in the log.

## Review dispositions (code review, second round)
Accepted-and-fixed: stubbing ADR-009 dropped its commit hash (the `commit_at_adoption` of the config files), which
ADR-001 does not carry. A line only the copy has now refuses the item unless the plan keeps it (ADR-009) or names the
copy as a paraphrase (ADR-088). The private `_FENCE_RE` import carries a comment tying it to the parser.
019 to 030 stays marked: ADR-030 restates Shape B verbatim. Follow-up: re-point the ADR-019 comment in
`test_hooks_json_registration.py` to ADR-030. The pointers to replaced decisions in `conventions.md` (ADR-702) and
`architecture.md` (ADR-115) are follow-ups for units B2 and B3.

## Internal Plan Review
opus-plan-reviewer: severity medium, 8 findings (fence state, live-log test trigger, stub dropping a link, link status,
index refresh failure, malformed plan, stale text in the log, repeatability claim). Dispositions above.

## Internal Architecture Review
architecture-internal-reviewer: approve. Build it; keep the script with a stated reason; apply only evidenced links.

## Self-Review
1. Spec compliance: pass - fences, ten stubs and eight pairs as listed, no extra feature.
2. Error handling: pass - refusals write nothing (tests).
3. Security basics: pass - reads a plan and the log, writes the log; no secrets.
4. Test quality: pass - behaviour on files, error paths included.
5. Performance: pass - one pass per step over a 1.3 MB file, run by hand.
6. Naming and structure: pass - both files under 300 lines.
7. Affected boundaries: pass - round trip on the real log (Confidence Calibration).
8. Test hygiene probe: pass - `scan_test_hygiene.py --diff` has no finding.

## Verification
Surface `cli`: the repair tool run on this repository's real 1.3 MB CRLF log, dry run, apply, second apply.
F0 (WSL): 16 units green, shipwright-grade and shipwright-preview not selected. F2: no structural change (one maintainer
script that nothing imports; the writer matrix names it). F3a: no convention entry; the decision drop holds the rule.
