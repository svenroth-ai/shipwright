# Iterate: curated agent docs merge as text, not union

Run: iterate-2026-12-09-gitattributes-merge-text · Type: CHANGE · Complexity: medium (cross_component: `gitattributes_*`)

## Request (operator decision, 9 December 2026)
Remove `merge=union` for `.shipwright/agent_docs/architecture.md` and `conventions.md` in managed projects. Since agent-docs B4 nothing appends lines to them; union works only in local merges (ADR-645) and silently keeps both versions of a sentence edited in two branches. `shipwright_events.jsonl` and `.shipwright/triage.jsonl` keep `merge=union`.

## Acceptance criteria
- AC147 (FR-01.11): a same-sentence edit in two branches conflicts, in a new project from the start and in an older project after the self-heal; the two JSONL logs still union.

## Spec Impact
- **Classification:** modify
- **MODIFY:** FR-01.11 gets AC147.

## Finding: old dated lists need nothing more
The skills close the `## Architecture Updates` / `## Convention Updates` / `## Learnings` lists (F2.md line 18, reflection.md of iterate/build/test/deploy: notes go to the doc inbox). Nothing appends to an old list, so nothing can collide there; the explicit `merge=text` line is the whole change.

## Out of Scope
Removing old `merge=union` lines from existing projects (a later line wins; the heal appends, never rewrites). Any change to the JSONL logs' union.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `gitattributes_union.merge_into` / template | git (attribute resolution) | `.gitattributes` |

## Confidence Calibration
- **Boundaries touched:** `.gitattributes` text (producer: merge_into, consumer: real git).
- **Empirical probes run:** real-git merges: fresh fragment conflicts on a same-sentence edit; old union file merges silently (negative control); healed old file conflicts; `git check-attr` on this repository says `merge: text`.
- **Test Completeness Ledger:** see F5 `test_completeness` (all `tested`).
- **Confidence-pattern check:** depth: custom-driver and comment-line edge cases covered; breadth: template, merge_into, self-heal commit path, adopt scaffolder, this repository.

## Verification
- **Surface:** none
- **Justification:** no startable UI/API surface; behavior is git attribute text exercised by real-git tests.

## Internal Architecture Review
Ran: yes (architecture-internal-reviewer, opus, brief and spec only). Verdict: build it, scope template plus self-heal, no smaller option worth it. Two completeness points, both answered in the code, not by new work: the heal checks the driver git would resolve (`missing_text_paths`: absent or `union` is repaired, any other driver is left alone) and a second run changes nothing (tested). A long-lived branch that still appends to an old dated list now gets a visible conflict instead of a silent union: accepted, the intended result.

## Internal Plan Review
Ran: yes (opus-plan-reviewer, opus). 2 medium, 3 low. Fixed: CRLF was dead code because both callers read with universal newlines (now `newline=""`, tested byte-for-byte); the never-override check now reads `/`-anchored paths, `-merge`, `binary`, `!merge` (tested). Documented: globs, `.git/info/attributes` and nested attribute files are not read. Not changed: the heal commit subject still says "union merge driver" (a separate commit-checks test lists it as accepted; cosmetic).

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-09-gitattributes-merge-text/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed
- **Findings:** none
- **Reconciliation:** no option was withheld from the brief; nothing to reconcile.

## External Plan Review
glm=revise-leaning, openai=revise. Accepted and fixed: the self-heal now asks `git check-attr merge` (a glob rule or nested file with another driver is left alone; tests added for a glob `ours` rule and for a deliberate `union` re-added by the user, stable on the second run). Documented: `.git/info/attributes` or a nested file that still resolves `union`, and merges from a checkout that still resolves `union`. Mixed EOL finding: covered by the CRLF byte-for-byte test (appended lines follow the file's EOL).

## Doubt Review
Ran: yes (doubt-reviewer, opus). 1 high, 1 medium, 2 low, each answered:
- HIGH (fixed): `shared/tests/test_parallel_merge_cascade_integration.py` still relied on `merge=union` for parallel prepends to `architecture.md` and failed (`integrate` returned `blocked`). Rewritten: each branch edits its own section (merges as text), the churn and JSONL legs are unchanged, and a new test shows a same-sentence edit blocks the drain with the doc named. 4 passed. This is the run's `integration` ledger behavior.
- MEDIUM (accepted, documented): mixed cache versions can re-add `union` for a project holding only `merge=text` lines; bounded to one extra commit per direction. Cache sync right after the merge (CLAUDE.md procedure).
- LOW (documented): `merge.default` is overridden by the explicit line.
- LOW (rebutted): heal commit subject stays, a commit-checks test lists it as accepted; renaming means touching every matcher for a cosmetic gain.

## External Code Review
glm=approve, openai=revise (2 medium, 1 low). Fixed: existing trailing bytes of `.gitattributes` stay an exact prefix (test); a missing root file no longer writes a rule over a driver git already resolves (test). Documented, not changed: an exact `merge=text` line followed by a glob `merge=union` is not healed (text check decides idempotency; both reviewers' stance: the project's own glob choice, the heal does not fight it).
