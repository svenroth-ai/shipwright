# Iterate Spec: a4-adr-retention

- **Run ID:** iterate-2026-12-07-a4-adr-retention
- **Type:** change (campaign `agent-docs`, unit A4)
- **Complexity:** medium
- **Reaches customers:** yes (the rule in the help of both decision writers and in iterate F3).
- **Source:** `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md` unit A4, decisions 6b-3, 6c.

## Goal
A record of finished work is not a decision: its body leaves the decision log, a short stub keeps its number, and the
tools that record a decision say so.

## Findings before the build
- The index was already 70,231 bytes, under the 80,000-byte ceiling, so no class was stretched to reach it.
- Readers of entry fields: `Run-ID` (WebUI `decisions.ts`, `lib/rewritability_links.py`, F11, drop targets),
  `Section` (build check C4, `lib/plan_gate_extras.py`), the title (WebUI drop de-duplication, phase matching),
  `Date` / `Status` / `Superseded-by` / `Supersedes` (index, F2, F3), `Details` (F4). `Commit` is read only by adopt's
  hollow-entry detection, which flags an empty commit value and accepts a missing line.
- Readers of the removed text: the WebUI mission view renders the whole entry block, so for a stubbed run it now shows
  the fields only (accepted: that is what a stub is); `check-design-contradictions.py` de-duplicates on the decision text
  of `Plan Design Decision` entries (the tool refuses to stub those); build check Q1 and the session handoff read the
  latest entry only (not stubbed).
- `ADR-NNN` in the size baseline names a file under `.shipwright/planning/adr/`, not a log entry. Two test comments and one
  convention line cite log entry 019, now a stub that names its successor 030 (follow-up: re-point them).

## Design
- Stub: the original heading, then `Status`, `Superseded-by` / `Supersedes`, `Date`, `Section`, `Run-ID`, `Details` and a
  `Commit` line only when the original carries a real hash. Context, decision, consequences, rationale and rejected
  options are removed.
- A finished-work stub gets `Status: deprecated` (the brief's word), so it leaves the in-force index and is listed beside
  the replaced decisions.
- `scripts/repair_decision_log.py` (maintainer tool from A3) gains the plan section `stubs`. It refuses an unknown class,
  a `superseded` stub for an entry the log does not mark replaced, a finished-work stub for a replaced or replacing
  entry, and an entry that holds a code block. A second run changes nothing; line endings are kept.
- `lib/adr_retention.RETENTION_RULE` is the one wording; both writers print it in `--help`; F3 states it and says how the
  log is read (index, then search) in place of the "always-loaded" sentence.
- Replayed from `origin/main`'s log; no hand edit.

## Classification
Deterministic pre-pass (titles, existing status), then a model pass over the candidate bodies. The list with class and
evidence for every stubbed entry is `iterate-2026-12-07-a4-adr-retention/retention-plan.json`. Removed text is
recoverable from git (`git show bca3503f0:.shipwright/agent_docs/decision_log.md`).

| Class | Count | Entries |
|---|---|---|
| superseded | 8 | 019 054 115 149 403 488 523 702 |
| split | 4 | 203 504 559 576 |
| baseline | 5 | 215 220 225 256 703 |
| wrap-up | 11 | 265 450 579 608 620 632 683 701 735 783 784 |
| clarify | 13 | 089 116 137 200 201 206 219 453 464 543 645 686 689 |
| upkeep | 25 | 017 038 090 101 138 177 246 261 284 345 407 410 436 494 510 513 573 595 637 642 666 725 733 741 802 |

`upkeep` (one-off maintenance: dependency bumps, record fixes, test backfills, catalog entries) goes beyond the
brief's four named examples.

### Unsure: body kept
| Entry | Why it stays |
|---|---|
| 042 | only partly replaced |
| 066 | states an artifact-path and dependency-update invariant |
| 067 | rule: drift tests live in the repository |
| 080 | a test docstring cites its reasoning |
| 127 | rule: planning documents go through an iterate |
| 141 | describes a live gate harness |
| 226 | brand positioning |
| 229 | rule about personal data in a public repository |
| 289 | pins a replay corpus |
| 452 | the recorded reason a criterion is unbound |
| 466 468 469 | test backfills whose titles also state how a criterion is bound |
| 467 | reasons for unbound criteria, no linked spec |
| 481 | decision not to build a gate |
| 533 | operator decisions that live in code |
| 546 | decision not to tag by hand |
| 680 | rule: the spec follows the code |
| 716 | rule for moving criteria |
| 776 | split instead of a baseline entry |
| 071 | how an audit watermark trips again |
| 095 105 | how to treat a path allowlist |
| 175 | what the size gates block, and a regeneration trap |
| 232 | never move a pushed tag; no history rewrite |
| 259 409 | the only statement of the rule for amending compliance evidence |
| 465 475 476 | rules for binding a test to a criterion |
| 470 | decision to record a defect instead of fixing it |
| 512 | very oversize files are never grandfathered in bulk |

## Acceptance Criteria
- FR-01.11 AC116 (new, unconfirmed): the help of both decision writers states what is not a decision.
- `decision_log_index.md` is at most 80,000 bytes (64,664).
- F2, F3, F4 and G3 pass on the resulting log; every `(number, title, Run-ID)` the WebUI reader extracts is unchanged.

## Spec Impact
- **Classification:** modify
- **ADD** (new FR appended): none
- **MODIFY** (existing FR changed): FR-01.11 gains AC116
- **REMOVE:** none

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `scripts/repair_decision_log.py` | `lib/decision_log_index.py`, `tools/verifiers/common.py`, `lib/plan_gate_extras.py`, `lib/rewritability_links.py`, WebUI `decisions.ts` | decision log markdown |

## Out of Scope
- No automatic stubbing of new entries and no new drop flag. 286 entries were recorded in the last 60 days and the
  index has room for about 175 more lines, so the ceiling is reached in about five weeks unless entries are retired by a
  later sweep or unit A5 / a follow-up adds a mechanism.
- The WebUI repository is not changed.

## Confidence Calibration
- **Boundaries touched:** decision log markdown.
- **Empirical probes run:**
  - Replay on `origin/main`'s log: 818 entries before and after, 66 changed, titles unchanged, no `Date`, `Section`,
    `Run-ID`, `Details`, `Supersedes` or `Superseded-by` line lost; second run changes nothing; CRLF only, no BOM.
  - The WebUI's own `splitAdrBlocks` / `blockRunId` run on both logs: 818 blocks, 761 run ids, identical.
  - Compliance audit groups F and G: F2, F3, F4, G3 pass.
  - LF and CRLF fixtures round-trip in `shared/tests/test_repair_decision_log_retention.py`.
  - The first probe of `is_stub` found that an in-force entry holding only fields read as a stub; fixed (status
    required), then two further probes found nothing.
- **Not probed:** the WebUI browser specs `mission-decisions-drops` and `A16` were not run: they live in the other
  repository and seed their own fixture logs, so they do not read this log.

## Accepted one-off gate exception
This run edits `decision_log.md` directly (the retention sweep is the work), so F11 reports the error
"no direct decision_log.md write (iterate)". The maintainer allowed this for units A3 and A4 only ("1. ja" to the
orchestrator). No check or verifier is changed. Every other F11 check must be green.

## Internal Architecture Review
Verdict `revise` (not a reject). (1) Medium: new records are held out of the index by prose only; suggested a write-time
marker. Not built here: the brief scopes the shipped change as the rule in the tool help and F3, a marker spans the drop,
the aggregator and the writer (all at their size limits) and unit A5 changes the same drop. Handed to the maintainer as an
open decision. (2) The index target is carried by the status change, not by removing bodies; stated as such. (3), (4)
`deprecated` and the review of cited entries: accepted as the brief's word; unsure entries keep their body.

## Internal Plan Review
Severity medium. Accepted: 259, 409, 512, 465, 475, 476 keep their body, as do 071, 095, 105, 175, 232 and 470 for the
same reason; the WebUI body rendering and three more readers are listed above; the tool refuses to stub a plan design
decision; the commit-line wording and the citation sentence are corrected.

## External Plan Review
GLM `approve`, second reviewer `revise`. Rejected with reason: a separate approval for `upkeep` (the brief's rule is "a
record of finished work"; its four words are examples; the class is named to the maintainer in the PR); a body fingerprint
per plan item (entries are append-only, and a supersession mark already makes the tool refuse); pinning commit hashes
(a hash is copied verbatim from the entry or the line is dropped, never chosen); a second durable pointer to the removed
text (`bca3503f0` is on `main`). Architecture review: both `approve`.

## Verification
- `shared/tests`: retention stubs, the A3 repair tests (stub detection now shared), the writers' help text.

## External Code Review
Both `revise`. Fixed: a last heading without a line ending was glued to the status field; a placeholder that merely
contained a hash-shaped word was kept as a commit; `Supersedes` now leads the block like `Superseded-by`. The replayed
log is byte-identical after these fixes. Rejected with reason: "log, indexes and plan are missing" (they were left out of
the review payload on purpose, they ship in the same commit); the fence check already matches opening and closing fences.

## Self-Review
1. Spec Compliance: pass - the brief's done-when items hold except the WebUI browser specs, which were not run.
2. Error Handling: pass - every refusal writes nothing and names the reason.
3. Security Basics: pass - local maintainer tool, no new input surface.
4. Test Quality: pass - LF and CRLF round trips, refusals, second run, help text.
5. Performance Basics: pass - one-off pass over one file.
6. Naming & Structure: pass - one rule wording, tool stays under 300 lines.
7. Affected Boundaries: pass - producer and readers listed; the WebUI parser functions were run on both logs.
8. Test Hygiene Probe: pass - no finding.

## Fix round (code and doubt review on fea4f0937)
- The rule's examples were ambiguous for a customer project; they now name a size-check baseline number and a routine
  version bump, with the counter-example that a limit users feel or a chosen or pinned dependency is a decision. The
  promise of a later stub is gone (nothing does that for a customer). F3, the changelog drop and AC116 match.
- The tool now reads fields with the parser's own patterns (`scripts/decision_log_stubs.py`), refuses a kept field that
  wraps, refuses a finished-work stub another entry names as its successor, and keeps a commit line that starts with a
  hash. Replayed from `origin/main`: the log is byte-identical to the one reviewed.

## Follow-ups for units B2 and B3 (agent-doc pointers to stubbed entries, not edited here)
- `conventions.md`: line 454 (ADR-019, whose upgrade-in-place rule is in ADR-020), 737 (ADR-017), 739 (ADR-019),
  748 (ADR-038), 776 (ADR-089), 961 (ADR-702).
- `architecture.md`: line 490 (ADR-115).
- Other mentions of 089 and 116 in both files name files under `.shipwright/planning/adr/`, not log entries.
