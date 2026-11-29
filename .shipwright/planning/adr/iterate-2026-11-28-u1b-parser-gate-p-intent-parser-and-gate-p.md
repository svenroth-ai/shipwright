# intent.md parser, Scenario paths parser and advisory audit group P

Run-ID: iterate-2026-11-28-u1b-parser-gate-p (campaign intent-pyramid, unit U1b)

## Decision
1. `shared/scripts/lib/intent_parser.py` (stdlib only) turns `intent.md` into the shape of `intent.schema.json`. It is structural: it raises `ValueError` on a missing or malformed front matter, an unknown or repeated key, an unsupported version, an unknown, repeated or out-of-order section, any non-blank line that is not an element, an id of the wrong kind for its section, a name on a non-capability and a repeated id. Zero-padding is part of the id. What the schema owns (status vocabulary, padding width, no FR id in a text, a capability needing a name) stays with the schema, so a file that breaks those still parses and the exact rule is named. No limit on counts or length. The test-local reference parser moved here; `test_intent_schema.py` imports it.
2. `shared/scripts/lib/scenario_paths.py` parses the AI-owned `## Scenario paths` table (`SCN | FRs it passes`) and merges rows across specs. It reports tokens verbatim and judges none.
3. `FrTableRow` gains `capability_cell` and `capability_from_named_col`, by header name only. Group P reads them now; the capability map of U2a2 and the filling of the column in U2b read the same cell, which is why they live on the shared row type and are not re-derived inside the group.
4. Audit group P (`group_p.py`), ADVISORY, in the default group set: P0 parses, P1 each live FR names exactly one existing CAP, P2 each CAP has an FR, P3 each CAP that has FRs has an SCN through the paths, P4 paths name live FRs, P5 paths name real SCN ids, P6 information only (counts, longest sentence, no size rule). No finding is ever `fail`. Without `intent.md` every check is `skip` "not applicable". A seeded violation trips exactly one rule: an FR naming zero, several or an unknown CAP counts toward no CAP, and a CAP without FRs is P2 alone.
5. **Capability move: no change-history or drift entry (follow-up decision of U1a).** Moving an FR to another capability is AI-owned bookkeeping and does not change what the FR promises, so the baseline digest, the label hits and `fr_change_history` stay blind to it, by design. What a move does change, the coverage of the two capabilities involved, is observed on every audit run by P2 and P3, and a move that orphans a CAP shows up there. Nothing was implemented. Open for U2b: whether FILLED values deserve a digest.

## Known properties
- `test_intent_schema.py` now validates the shipped parser against the schema, so the independent reference is gone. `test_intent_parser.py` keeps literal parsed assertions (ids, names, statuses) so a parser regression cannot make the schema test vacuously green.
- With no `## Scenario paths` table anywhere, P3 reports every CAP that has FRs. That is accurate (no scenario reaches it) but noisy until U2b writes the paths.
- A path row naming an unknown SCN counts toward no CAP (P5 alone); a path step naming a retired or unknown FR is P4 alone.
- `compliance_lifecycle.ALL_GROUPS` is deliberately not widened: backlog convergence expects A-I and a never-failing group has nothing to converge. The exclusion is in code (`ADVISORY_ONLY_GROUPS`), and the registry-vs-lifecycle test now pins registry == ALL_GROUPS + ADVISORY_ONLY_GROUPS. P still runs in `run_audit` and the Stop hook (default set).
- While no spec carries a Capability column (U2b fills it) P1 prints one line and P2/P3 skip; once any spec has it, an FR from a spec without it is a P1 hit.
- `shared/config/gate_catalog.json` catalogs phase-skill question gates, not audit groups; not changed.
- Element status (confirmed or assumption) changes no rule here; reading a `confirmed` without a confirmation record as `assumption` is U2a1.

- Three documented exceptions to one-seed-one-rule, each pinned by a parametrized test: a padding error in intent.md (`CAP-1`) is P0, P1 and P2 (the specs still name `CAP-01`); a blank Capability on a CAP's only FR is P1 and P2 (unassigned, and the CAP has no valid FR); an unknown FR on a CAP's only path is P3 and P4 (the CAP of an unknown FR is unknowable).

## Architecture Review
External (GLM, OpenAI): approve / **reject**. Internal: see below. The orchestrator ruled to keep group P (decision of 2026-11-28, after the runner halted on the reject).

openai (verbatim): "Category: simpler-alternative; Severity: medium; Finding: A dedicated group adds a permanent catalog entry and reporting surface for checks that share group I's trigger and advisory behavior. Suggestion: Add the intent cross-checks as a named advisory detail within group I."

| Finding | Disposition |
|---|---|
| openai: fold the checks into group I (reject) | rejected-with-reason: the brief (rev 11, sections 6 and 9, U1b) and the operator-approved campaign name "audit group P" explicitly; brief section 9 U11 later flips gate P to BLOCKING per project while group I stays advisory, which needs P to be its own group (folded into I, the flip would have to split I's checks by detail id). Group I is also FR hygiene over spec text, a different subject. |
| glm (low): are the two FR-row fields needed besides group P? | rejected-with-reason: yes, U2a2 (capability map from the Capability column) and U2b read the same cell; deriving it in group P would duplicate the header lookup the reader owns. |

## Internal Architecture Review (architecture-internal-reviewer, opus)
approve (worth building; option A is the smallest that gives the schema a runtime consumer; B has no consumer, C blurs group I or breaks the advisory constraint). Medium: acceptance criteria still TBD and three degraded states unspecified (parse error, intent.md present but specs not yet linked, element status) - worked in: the three states are decided and tested (P0 advisory, no-column single line, status ignored by every rule, `confirmed`-without-record deferred to U2a1). Low: parse front matter safely (done: plain line reader, no YAML), quote intent text as data (reports only quote ids and counts; P0 echoes at most 160 characters of a parse error).

## Internal Plan Review (opus-plan-reviewer)
Medium, all accepted-and-fixed:
- Nothing ran the schema-owned rules the parser hands off: P0 now validates the parsed document against `intent.schema.json` (jsonschema, a plugin dependency) and lists each broken rule as an advisory hit; tests for padding, status word and an FR id in a text.
- One seed = one rule broke for an unknown SCN or a retired FR on a CAP's only path (P3 echoed it): a row already reported by P4/P5 still links its CAP; two tests.
- Repos with intent.md before U2b flagged everywhere: `capability_from_named_col` is now read; with no Capability column in any spec P1 prints one line and P2/P3 skip as not applicable; an FR from a column-less spec next to a spec that has it is a P1 hit.
- Gate catalog: `shared/config/gate_catalog.json` catalogs phase-skill question gates, not audit groups, so it is deliberately not changed (the spec's "gate catalog" line is read that way); docs/hooks-and-pipeline.md Stop-hook mentions now say A-I plus the advisory group P.
Low, accepted-and-fixed: disagreeing Capability cells for one FR across specs are a P1 hit; scenario paths: a second table under the same heading brings its own header, parenthesised remarks in the FR cell are not tokens, fenced blocks are skipped, P4/P5 hits are deduplicated; quoted front-matter values are unquoted and an empty block has its own message; P0 error text is capped at 160 characters. Low, rejected-with-reason: sharing parsed rows through the audit `data` payload (negligible cost, no other consumer yet); an H1 title between the front matter and `## Intent` stays an error because every non-blank line must parse (the U0 format has none).

## External-Plan-Review-Findings
| Finding | Disposition |
|---|---|
| openai (high): P1 must resolve to a declared CAP | accepted-and-fixed: P1 requires exactly one CAP id that exists in intent.md; test with an unknown CAP |
| openai (medium): P2/P3 report the same defect | accepted-and-fixed: P3 only for CAPs that have FRs; an FR with zero/several/unknown CAP counts toward no CAP; each seeded violation is asserted to give exactly one rule id |
| openai (medium): paths parser failure behaviour | accepted-and-fixed: tokens reported verbatim, judged by P4/P5; a missing table is the empty list (P3 noise noted above) |
| openai (medium): advisory contract through the default entry point | accepted-and-fixed: `run_all` test with a seeded P hit and with a broken intent.md, `any_fail` unchanged |
| glm (medium): malformed intent.md | accepted-and-fixed: P0 reports the parse error as advisory, P1-P6 skip |
| glm (medium): reference parser independence lost | accepted-and-fixed: literal assertions kept, noted above |
| glm (low): legacy specs without a Capability column | accepted-and-fixed: covered by a P1-only test |
| glm (low): compliance-output baselines beyond the four pinned tests | accepted-and-fixed: swept; the four default-set pins were the only ones |
| glm (low): acceptance criteria TBD | rejected-with-reason: the spec's done-conditions are pinned by the group P tests (seeded rules, clean fixture, not applicable) |

## Self-Review
1. Spec compliance: pass, parser, paths parser, group P, tests, docs, decision. 2. Error handling: pass, ValueError names the line; group P never raises on a bad intent. 3. Security basics: pass, read-only, no shell, no network. 4. Test quality: pass, exact-one-rule seeded cases, clean, legacy, huge, default-run. 5. Performance: pass, one pass over the specs. 6. Naming and structure: pass. 7. Affected boundaries: pass, intent.md -> parser -> schema and spec table -> reader -> group P are round-tripped by tests.

## Confidence Calibration
Boundaries: intent.md to parsed shape to schema (sample, malformed, CRLF, BOM, 390 long elements); spec FR table to reader to group P (with and without the Capability column, retired rows); Scenario paths table (separators, header-only, missing, merged across specs). Probes with findings: the P2/P3 double report (fixed, probe again clean). Not probed: a spec whose FR table has two Capability columns (first wins, as for every named column).

## External-Code-Review-Findings
| Finding | Disposition |
|---|---|
| openai (medium): an FR with a blank Capability that is its CAP's only FR trips P1 and P2 | rejected-with-reason: both facts hold (the FR is unassigned AND the CAP has no valid FR); the code cannot know which CAP a blank cell meant. Seeded cases use CAPs that keep another FR |
| openai (medium): an unknown FR on a CAP's only path trips P4 and P3 | rejected-with-reason: the CAP of an unknown FR is unknowable, so the path link really is missing; a retired FR or an unknown SCN (CAP knowable) is not echoed, with tests |
| openai (medium): a blank line between two Scenario paths tables left the second header as data | accepted-and-fixed: header rows are recognised by their first cell (`SCN`, `Scenario`), not by position; tests for blank-line and header-less tables |
| glm (medium): missing jsonschema read as a clean P0 | accepted-and-fixed: P0 says "schema rules not checked (jsonschema unavailable)" |
| glm (low): FR shared by a spec with and without the column read as a conflict | accepted-and-fixed: column-less specs hold a gap, not a value; test |
| glm (low): a data row after prose swallowed as header | accepted-and-fixed: see header recognition above |
| glm (low): retired FR with a multi-token Capability cell | accepted-and-fixed: only a single clean token links |

## Internal Code Review (code-reviewer, opus)
Medium: the P0 padding seed echoed as P1/P2 (kept, documented and pinned; the status-word and FR-id seeds are asserted P0-only). Low, all accepted-and-fixed: a header worded differently (`Key scenario`) was read as data (the row above an alignment row is the header); Capability cells and path cells tokenised differently (one `id_tokens` helper, remarks and backticks dropped, tests); literal U+FEFF in the source (escape); front-matter fences with trailing spaces.

## Internal Doubt Review (doubt-reviewer, opus)
High, accepted-and-fixed: `shared/tests/test_audit_group_registry_stop_gate_integration.py` asserted registry == `ALL_GROUPS` and went red once P registered; the exclusion now lives in code (`ADVISORY_ONLY_GROUPS`) and the test pins registry == both sets with no overlap (the earlier "four pins only" sweep missed this shared-root test). Low, accepted-and-fixed: a retired row of a still-live FR could lend it a capability (the retired fallback now applies only to ids that are not live; test); the literal U+FEFF in `intent_parser.py` was still there (now the escape). Attacked with nothing found: shared-lib loading via `load_shared_lib`, `FrTableRow` default fields (the one other constructor uses keywords), Stop-hook and lifecycle wiring (merge and release scopes pass only ALL_GROUPS), a repo with intent.md and only column-less specs, false greens in the seeded tests.

## Known limits
- The parser is read-only and lossy: blank lines, quoting and the CAP name (kept apart from its text) are not preserved. There is no canonical writer yet: U2a2 owns the canonical form, every writer goes through it and re-parses before writing, and the hash scope of a CAP element (name plus text) is decided in U2a1.
- "Advisory" is enforced by convention (no P finding is ever `fail`) and by `ADVISORY_ONLY_GROUPS`. Flipping gate P to blocking (brief section 9 U11) means moving P from `ADVISORY_ONLY_GROUPS` into `ALL_GROUPS` and `MERGE_GROUPS` in the same change.
