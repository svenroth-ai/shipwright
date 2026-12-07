# Iterate Spec: a2-adr-superseded-index

- **Run ID:** iterate-2026-12-07-a2-adr-superseded-index
- **Type:** feature (campaign `agent-docs`, unit A2)
- **Complexity:** medium
- **Reaches customers:** yes (a new tool flag and a new index format in every project).
- **Source:** `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md` section 2 unit A2, decisions 6c-3 and 6c-7.

## Goal
Agents read the decisions in force, not the history. A decision can be recorded as replaced by a later one, and the
index agents load before they work (142 KB today, ceiling 80,000 bytes) lists only what is still in force.

## Parser inventory (done before the format change)
| Reader of `decision_log.md` or the index | What it reads | Effect of the new lines and rows |
|---|---|---|
| `lib/adr_headers.py` (F1/F2/F3, Group G3, Phase-Quality) | headings, first `Status:` match, `Supersedes:` | gains `superseded_by`; `superseded` was already a valid status |
| F1, F2 and compliance G3 (through `parse_adr_headers`) | heading grammar | now also see colon-less, dash and indented (up to 3 spaces) headings |
| `lib/adr_parser.py` (Q1 ADR substance) | body labels | unknown labels were appended to the previous section; two aliases added |
| `verifiers/common.py` F3 | `Supersedes` targets exist | also checks `Superseded-by` targets |
| compliance `group_f.py` (F1-F4), `_group_f_adr_sections.py`, `group_g.py` G3 | checks above, entry line counts, ids | unchanged (two extra lines per superseded entry) |
| compliance `collectors/rtm.py` | a closed set of field labels | extra labels ignored |
| `generate_session_handoff.py` | text of the last entry | unchanged |
| `verifiers/decision_log_gate.py` | `### ADR-NNN` and `Run-ID:` | unchanged |
| `integrate_regenerate.py`, `churn_merge.py`, changelog `release_commit.py` | index file paths | learn the second file |
| `lib/derived_indexes.py` | calls the one rebuild function | unchanged (that function writes both files) |
| `artifact_migrations.py` | exempt path list | learns the second file |
| `agent_doc_ceiling` (C2) | size of the index | unchanged, reports the new size |
| Mandated readers: iterate `context-loading.md`, build and plan `first-actions.md`, project `step-1-interview.md` | prose about the index | updated |
| WebUI `server/src/core/mission-context/decisions.ts` (separate repo, read only) | `decision_log.md` by `Run-ID` | no change needed; never reads the index. A superseded entry renders its two new lines as plain bullets |
| WebUI `mission-context/decision-drops.ts` | drop JSON, a closed set of keys | ignores the new `supersedes` key, so a pending drop does not show what it replaces (follow-up) |
| leadwright (private; named by path only): `lib/decision-log-blocks.ts` and its callers | `decision_log.md` | no index reader found |

## Design
1. New `shared/scripts/lib/adr_supersede.py`: fence-aware entry spans (ADR, DR and the old `## ADR-NNN | ...` form),
   `parse_targets` (`ADR-NNN[,ADR-NNN]`, anything else is an error), `check_targets` (target exists exactly once, not
   already replaced by another decision), `mark_superseded` (removes every `Status` field line of the target and writes
   exactly one `- **Status:** superseded` plus `- **Superseded-by:** ADR-MMM` directly under its heading).
2. `write_decision_log.py --supersedes`: the new entry carries one `- **Supersedes:** ADR-NNN` line per target; all
   checks run before the single write, so a refusal changes nothing (exit 2).
3. `write_decision_drop.py --supersedes`: targets checked against the current log (exit 1, no drop); stored as
   `"supersedes": ["ADR-NNN"]` (key omitted when empty).
4. `aggregate_decisions.py`: a drop whose `supersedes` is not an array of ids, or names a missing or already replaced
   decision (also one replaced by an earlier drop of the same release), stays on disk and is reported, like any other
   invalid drop; the release continues. Changed at the plan review: writing such an entry would leave a claim the
   target's `Superseded-by` contradicts, and the direct writer refuses the same input.
5. F3 (`verifiers/common.py`) also fails on a `Superseded-by` target that does not exist or that names no decision.
6. `decision_log_index.md` lists decisions in force: `- ADR-NNN YYYY-MM-DD <title>` (title at most 85 UTF-8 bytes, no
   link), design entries as `- DR-NNN (design) YYYY-MM-DD <title>`, `undated` when the entry has no date line.
   Out of force: own `Status` superseded, deprecated or rejected, an own `Superseded-by`, a later entry's `Supersedes`
   field, or the legacy `(supersedes ADR-NNN)` title marker. Those go to `decision_log_index_superseded.md`, created
   only once there is something to list.
7. Prose and docs that describe anchored rows change in the same diff.

## Acceptance Criteria
- [ ] AC114 (FR-01.11): recording a decision as replacing earlier ones marks both sides and refuses a missing or already replaced target.
- [ ] AC115 (FR-01.11): the index lists only decisions in force in short rows; the rest are listed in a file beside it.
- [ ] Done-when of the brief: F2 and F3 pass on a superseded entry; an entry carries exactly one `Status` line; a dangling `Superseded-by` fails; ADR-042 leaves the in-force index; drift test green; the size ceiling report shows the new index size.

## Spec Impact
- **Classification:** add
- **ADD:** FR-01.11 AC114, AC115. **MODIFY / REMOVE:** none.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `write_decision_log.py`, `aggregate_decisions.py` via `lib/adr_supersede.py` | `lib/adr_headers.py`, `lib/decision_log_index.py`, WebUI `decisions.ts` | markdown field lines in `decision_log.md` |
| `write_decision_drop.py` | `aggregate_decisions.py`, WebUI `decision-drops.ts` | drop JSON key `supersedes` |
| `lib/decision_log_index.py` | every mandated reader, `agent_doc_ceiling` | `decision_log_index.md`, `decision_log_index_superseded.md` |

## Review dispositions (plan stage)
Architecture: GLM revise, second external reviewer revise, internal reviewer revise; no reject. All three propose a
forward-only link (write nothing into the old entry). Rejected: the campaign brief fixes the write-back
(`Status: superseded` plus `Superseded-by` on the target), because an entry is read by grepping its heading and must say
itself that it no longer holds; A3 builds its stubs on these two fields. Second reviewer "no second index file":
rejected for the same reason (brief). Internal: report each newly replaced decision: accepted (both writers print it,
the second file names the successor).
Plan, external and internal: accepted-and-fixed: all `Status` spellings read and removed; fence-aware field reading;
one entry definition for the index and the writer; target spelled as its heading; lock around read-modify-write;
targets checked before a number is given; two drops on one target; `supersedes` in the drop de-duplication keys;
messages without a way around the refusal; UTF-8 cut; same successor twice is a no-op.
Rejected-with-reason: a hard test that this repository's index stays under the ceiling (the ceiling tool reports it and
B4 makes it blocking; a test would turn a later ordinary release red); refusing to replace a rejected or deprecated
entry (replacing it is legitimate; git keeps the old status text). Accepted risk: an older cached aggregator ignores the
`supersedes` key of a newer drop.

## Review dispositions (external code review: GLM revise, second reviewer revise)
Accepted-and-fixed: `### Status` sub-heading inside a compact entry; a drop's `supersedes` must be an array; a
`Superseded-by` naming nothing still takes the entry out of force; an unbolded `Supersedes:` sentence is prose.
Rejected-with-reason: "record the second drop on an already replaced target" (design item 4 above was stale, now
corrected); "indexes not regenerated" (the generated files were left out of the review diff, they are in the commit);
`derived_indexes.py` unchanged (it calls the one rebuild); catching `OSError` in the writer (an `OSError` after the
write would read as "nothing written" and invite a duplicate); narrowing the `ValueError` catch (both refusals are
`ValueError`s and print their own message); keying `superseded_by` by line (both parsers agree on every heading outside
a code fence).

## Review dispositions (internal code and doubt review of 10e183137: seven medium findings)
All seven fixed: the log is read verbatim, keeps its line ending and is replaced atomically; the writer says "nothing
written" only for errors raised before the write; a rejected or proposed entry replaces nothing; a placeholder
`Superseded-by` is no field (this narrows the external review's point: only a value that names something else retires an
entry); F3 and the entry reader share the dash heading and compare ids by number; the drop schema knows `supersedes`;
kept drops are returned as data and appear in the release aggregate result. Also fixed: the behind-main hint,
struck-through status text, repeated parsing. Withdrawn after the second review pass: deleting a drop taken to be
recorded already (it lost a corrected second drop of the same run). Such a drop is kept, and its reason names the entry
to compare it with; nothing is deleted automatically.
Not done: `compliance-evidence.md` does not name the second index file (locked by the changelog golden lock), and the
changelog skill text does not yet tell the operator to read `kept_drops` (frozen).

## Confidence Calibration
- **Boundaries touched:** see Affected Boundaries.
- **Probes run:** a copy of this repository's real 1.3 MB CRLF log in a directory with a space, driven through the
  writer as a process: refusals for an already replaced, a fenced-only and a missing target left the bytes unchanged;
  a real two-target supersede changed only the status lines, kept CRLF, passed F2 and F3 (0.3 s). Finding: ADR-001..008
  of this log sit inside a code block (lines 156-326) and are in neither index (follow-up for A3). Second probe round
  (external review shapes) found the compact `### Status` gap, fixed.
- **First F0 run (red):** the compliance audit loads `adr_headers` by file path, without a package, so the new relative
  import broke Group G and every audit that registers it; fixed with a by-path fallback. Also fixed: the test tags used
  `FR-..AC` where the canonical form is `FR-../AC`, a stale lock allowlist entry, one path literal in a docstring.
- **Not probed:** a consumer log in a shape neither this repository nor the adopt templates produce.

## Size report
`decision_log_index.md` went from 142,302 to about 70,300 bytes (ceiling 80,000); longest row 106 bytes.

## Out of Scope
Repairing this repository's log (A3). Turning finished-work records into stubs (A4). Any change in the WebUI repository.
No skill file and no frozen file changes.

## Verification
Surface `cli`: the writer, drop writer, aggregator and index tool run as subprocesses against a project outside the
repository (an installed-plugin layout), then F2/F3 on the result.
