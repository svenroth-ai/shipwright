# Findings disposition: one answer line per finding

Campaign dfp-generator, unit G3. Spec: the unit spec and brief section G3. Complexity medium.

## Decision

Every finding of a campaign FINDINGS file gets one line `Disposition: <id>: <value>[; <value>]`. Values: `unit <name>`, `PR #<n>`, `accepted`, `operator decision: <text>`, `card <id>`, `later`. A finding is closed with exactly one well-formed line, otherwise open. `check_findings_closed.py` (read-only) lists the open ones; the F11 verifier list carries it as an advisory warning, and the generator's final report (G9) is the blocking caller. The format is written into `docs/plugin-conversion-rules.md`.

## Architecture Review

External (glm and openai): both `approve`. Internal (architecture-internal-reviewer): `approve` with revisions, taken: table rows get a block of lines after the table (documented); `later`, `unit`/`card` answers and `operator decision:` answers are reported apart (`deferred`, `assigned`, `operator_decisions`) so G9 can decide; an unreadable file or a fence that never closes is exit 2, never zero open; a deleted finding is not counted (git history shows it). Not taken, with reason: looking up unit, PR and card ids (shape-only check; a lookup needs the campaign state and the host); a reference check of operator-decision text (the text is the operator's recorded words, shown apart).

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| glm: inference from prose in the migration is risky | accepted-and-fixed: a line was written only where a campaign record states the answer (follow-up brief section 4, STOP3-REPORT decisions, the row's own FIXED/closed/Done words, merged PR numbers); everything else stays open (50 of 181) |
| glm and openai: duplicate and orphan lines | accepted-and-fixed: two lines for one finding leave it open; orphans are reported, also by the verifier |
| glm: `later` ambiguity for G9 | accepted-and-fixed: `deferred` list in the report |
| glm: id padding | rejected-with-reason: ids are matched as written (`D1` is not `D01`); the format section says ids are used as written |
| openai: placement for tables, fences | accepted-and-fixed: block after the table; fenced lines and `~~~` fences ignored, an unclosed fence is an error |
| openai: exit contract | accepted-and-fixed: 0 closed, 1 open, 2 unreadable or fence error; `--advisory` masks only 1 |

## Internal plan review (opus-plan-reviewer)

Taken: `assigned` list for unit/card; D61, D50, D65 relabelled `accepted` (agent observations, not dated operator records); unclosed and `~~~` fences; the pilot test pins 130 answered and 51 open; the verifier tells a deleted file from a read failure and a blind change set from "no FINDINGS file"; `deferred` uses the value's own pattern; orphans and duplicates appear in the verifier text. Not taken: an optional `gh pr view` check of PR values (G9 may add it).

## Migration sources (pilot file, 131 answered)

- Follow-up campaign brief section 4 (D63, D66, D69, D71, D89 to D113 and the Out/not-decided rows): units U1 to U11 and their merged PRs #1121 to #1167.
- STOP3-REPORT "Operator decisions (2026-11-27)": D34, D37, D38, D39, D40, D44, D45, D51, D60, D92, D96, D100 kept as built.
- The file's own statements: P4 closes F1a/F1b/F7 (D1, D2), P8a (D7, D8, D12, D24, D73 to D76, D81, D83 to D88, D91), P8b (D9, D15, D16, D20, D93 to D98, D101, D104, D106, D108), the stop-3 fix iterate (D21 to D23, D25, D109), the re-pin PR #1113 (D78, D99, D107), and the Proposed-fix column of D114 to D181 ("None", "Fixed", "Accepted", "Closed").
- Left open (50): rows with no recorded answer, or an explicit "Open" without a deferral.

## Review cascade (opus, at the finalization head)

Spec: PASS. Code: five low findings, accepted: a malformed Disposition line (dash, bold, lower case) is dropped silently and the finding stays open; the unreadable-file dict is built by hand; the verifier text prints empty groups; `valid_value` is not in `__all__`. Doubt: no high; taken: D2, D7, D133, D168, D72, D125 notes and D5 corrected in the pilot file; accepted as known limits: a finding without an id is invisible to the check (the generator always emits ids), an HTML comment or indented code block holding a Disposition line is read as live text, a backtick opener whose info text holds a backtick is read as a fence, `--advisory` still exits 2 for an unreadable file or an unclosed fence (the rules document says it always exits 0: the CLI docstring is exact, the document overstates), the line pattern is quadratic only on adversarial whitespace. D10, D11, D14, D17 may be answered by P3 to P5 but were not verified, so they stay open.

## Self-Review (7 items)

1. Spec Compliance: pass. Format pinned, pilot migrated, check reads it and reports its open rows, synthetic tests, rules document updated.
2. Error Handling: pass. Unreadable file, bad usage and an unclosed fence exit 2; malformed values keep a finding open.
3. Security Basics: pass. Read-only, no shell, regex without nested quantifiers on user text beyond one bounded note pattern.
4. Test Quality: pass. 32 tests: shapes, closed/open, duplicates, orphans, fences, CLI exit codes, verifier in a real git repo, the pilot file against an independent id count.
5. Performance Basics: pass. One pass over the text.
6. Naming & Structure: pass. New lib, check and verifier modules, all under 300 lines, no bloat entry.
7. Affected Boundaries: pass. The format is produced by a one-off migration and consumed by the reader; a real round trip (migrated pilot file through the CLI, 131 closed and 50 open) was run.

## Confidence Calibration

Probes: round trip of the migrated pilot file through the CLI and the library (agree); CRLF working copy read (the reader splits on lines, no CR left in values); a fence that never closes (found by review, fixed, probed again); a table-cell id with bold or padding (not a finding by design); a value with a semicolon inside a note (found: it split the value, fixed in the data, documented). Two consecutive probes found nothing after the fixes. Not probed: a finding id of three letters or a nested list item at depth two (the format pins the id set).
