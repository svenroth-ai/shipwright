---
run_id: iterate-2026-11-30-compliance-hygiene
type: change
complexity: medium
status: draft
---

# Iterate B - compliance hygiene (CLAUDE.md line cap, H1 bloat drift)

## Problem

Triage card **trg-5a5b204a** (compliance audit against `origin/main` c8babe963):

1. **F6** - the repo-root `CLAUDE.md` is 214 lines; the hygiene cap is 200.
2. **H1** - 15 files over the 300-line limit are not in `shipwright_bloat_baseline.json`. Three live under
   `plugins/shipwright-changelog/` (out of scope: a running campaign owns them). The other twelve (eleven split here,
   `test_gh_stub.py` left open below):
   `integration-tests/test_fr_table_shape_convergence.py` (311), `plugins/shipwright-compliance/scripts/lib/control_grade.py`
   (302), `plugins/shipwright-run/tests/test_single_session_waiting.py` (391), `shared/scripts/hooks/check_file_size.py`
   (302), `shared/scripts/tools/tests/test_f0_ci_parity.py` (335), `.../test_suite_gating.py` (302),
   `.../test_suite_selection.py` (310), `shared/scripts/tools/verifiers/changelog_checks.py` (302),
   `shared/tests/test_check_ci_gate_coverage.py` (331), `shared/tests/test_gh_stub.py` (363),
   `shared/tests/test_render_architecture_rules.py` (337), `shared/tests/test_tag_binding_infra_class.py` (333).
3. **Re-scan after merging `origin/main` 5133c9a05 (2026-12-02, coordinator):** main added three more H1 files outside
   the changelog plugin, split here too: `shared/scripts/tools/behavior_snapshot.py` (301),
   `shared/tests/test_aggregate_decisions.py` (302), `shared/tests/test_intent_confirmation.py` (492). The changelog
   campaign has finished; its plugin stays out of scope by instruction.

Scope is Sven-approved and fixed (nothing more): shrink `CLAUDE.md` by moving detail into the docs it already links
to, never dropping a rule, leaving "Review subagents: standing request..." and "Asking the user questions" verbatim;
split the oversize files properly, outside `plugins/shipwright-changelog/`, preferring splits over baseline entries.

## Acceptance Criteria
- [ ] **AC-1** `CLAUDE.md` is at most 200 lines; every rule it carried is still in `CLAUDE.md` or in the doc it points
  to; the two protected sections are byte-identical; the AGENTS.md parity sections are untouched.
- [ ] **AC-2** Every in-scope oversize file is at most 300 lines after a cohesive split; no test is deleted, weakened
  or edited (moved whole, decorators and bodies unchanged); per original file, the multiset of collected node-id
  SUFFIXES (`[Class::]name[params]`, path stripped) over the original plus its destination is identical before and after,
  and no moved test is `covers_none` infrastructure (the catalog grant is path-bound at the merge-base).
- [ ] **AC-3** Production splits keep every existing import path working (`control_grade._DIFF_COV_WARN_THRESHOLD`,
  `check_file_size._write_marker_entry`, `changelog_checks._extract_latest_version_from_changelog`,
  `tools.verifiers.changelog_checks.subprocess.run` patch target); no test monkeypatches a moved name (grepped), and the
  moved heading lookup is pure parsing (no subprocess). The hook runs end-to-end through its registered
  `uv run --no-project` command from a foreign cwd.
- [ ] **AC-4** No baseline entry is added; any file that cannot be split in this PR is named with the reason.

**Pre-build AC record (Step 2a):** one `unchanged` item (FR-01.18.AC02 - grading the same repository twice gives the
same grade; the scorer split must keep that true), listing every observable file of the diff; frozen in
`ac-record.jsonl`.

## Spec Impact
- **Classification:** none
- **ADD / MODIFY / REMOVE:** none
- **NONE justification:** behaviour-preserving refactor (file splits + moving prose between docs); no FR's observable
  behaviour changes. Reason code `behavior-preserving`.

## Out of Scope
- Anything under `plugins/shipwright-changelog/` (campaign `dfp-changelog-followups`, finished 2026-12-02; excluded by instruction).
- `shared/tests/test_gh_stub.py` - see "Left open" below.
- Baseline entries, ratchet tightening, CI coverage, timeouts.

## Design
| File | Split | New file(s) |
|---|---|---|
| `CLAUDE.md` | Pre-commit section condensed to a pointer (installer behaviour, override, glossary/rule refs moved into `docs/guide.md` "Bloat anti-ratchet" row; RTM gate already in `docs/hooks-and-pipeline.md`); duplicate Guide/Hooks bullets dropped from "Context" (both have their own sections above); ADR-044 rationale shortened to a pointer to its existing write-up; Documentation Guide paragraph reflowed. 214 -> 198. | - |
| `control_grade.py` | per-dimension scoring + diff-coverage constants -> | `scripts/lib/_grade_dimensions.py` |
| `check_file_size.py` (hook) | per-session marker writer -> | `shared/scripts/lib/bloat_marker_write.py` |
| `changelog_checks.py` | CHANGELOG.md heading lookup -> (git-tag lookups stay: tests patch `changelog_checks.subprocess`) | `verifiers/_changelog_heading.py` |
| `test_fr_table_shape_convergence.py` | per-FR live-catalog records -> | `test_fr_table_live_catalog_records.py`, helper `_fr_table_census.py` |
| `test_single_session_waiting.py` | CLI + Stop-hook tests -> (helpers stay: U6 and the campaign's U7 import them) | `test_single_session_waiting_cli_hook.py` |
| `test_f0_ci_parity.py` | diff-coverage parity section -> | `test_f0_diff_coverage_parity.py` |
| `test_suite_gating.py` | "applying" section -> | `test_suite_gating_apply.py` |
| `test_suite_selection.py` | references + real-map guards -> | `test_suite_selection_real_map.py`, helper `_suite_selection_fixtures.py` |
| `test_check_ci_gate_coverage.py` | AC4/AC5 + diff-coverage hard flip -> | `test_check_ci_gate_coverage_gates.py` |
| `test_render_architecture_rules.py` | profile-name safety + skill-prose guard -> | `test_render_architecture_rules_names.py`, helper `_architecture_rules_fixtures.py` |
| `test_tag_binding_infra_class.py` | stand-in corrections -> | `test_tag_binding_infra_corrections.py`, helper `_tag_binding_infra_fixtures.py` |
| `behavior_snapshot.py` | pure record + verdict (`SuiteResult`, `Verdict`, `SCHEMA_VERSION`, `build_snapshot`, `compute_verdict`) -> re-exported; imported relative to its package when loaded as `scripts.tools.*` / `tools.*`, the script's own folder (already `sys.path[0]` for a script run) only in script mode (changed after the external code review, d85d4ec7f) | `tools/behavior_snapshot_verdict.py` |
| `test_aggregate_decisions.py` | spec_ref + ADR INDEX.md section -> | `test_aggregate_decisions_adr_index.py`, helper `_aggregate_decisions_fixtures.py` |
| `test_intent_confirmation.py` | record-folder guard, F11 wrapper, option-preview tests -> (the `root` fixture is defined in each file) | `test_intent_confirmation_guard_f11.py`, helper `_intent_confirmation_fixtures.py` |

Shared helpers go into `_`-prefixed modules (the existing pattern in each root: `_fr_history_docs.py`,
`_resume_fixtures.py`, `profile_test_fixtures.py`) so test bodies keep their names and their tag-gate body digests.

## Left open
- **`shared/tests/test_gh_stub.py` (363)** - not split. Its tests are `covers_none("tooling")` infrastructure tests, and
  the test-tag gate grants that class only to a file listed in `shared/config/infra_test_paths.json` **at the
  merge-base** (a catalog edit in the same diff licenses nothing; the catalog test also requires every listed file to
  exist). A split therefore needs two merges: (1) create the target file and list it, (2) move the tests. It is also the
  release harness the running changelog campaign edits (U3/U4). No baseline entry is added either: a frozen `current`
  would make the pre-commit anti-ratchet block that campaign's next growth of the file. Re-checked 2026-12-02 after the
  campaign finished: the catalog constraint alone still forces two merges. Follow-up card trg-03b9b05f.

## Affected Boundaries
n/a - no serialized format changes. The marker file the hook writes keeps its producer function byte-identical (moved,
not edited); its consumer `bloat_gate_on_stop.py` is untouched.

## Confidence Calibration
- **Boundaries touched:** the `check_file_size.py` PostToolUse hook's import graph (now imports
  `lib.bloat_marker_write`); the compliance scorer's module graph (`_grade_dimensions`); the changelog verifier module
  graph (`_changelog_heading`); test-module graphs (new `_`-prefixed helpers).
- **Empirical probes run:** (1) per original test file, `pytest --collect-only -qq` node-id suffix sets before
  (origin/main) and after (original + destinations): identical for all nine split test files; (2) each split file
  and its sibling run for real (13/29/16/45/29/45/41/51 passed; grade 165, hook 173, changelog verifier 77);
  (3) the hook run end-to-end through `uv run --no-project` from a foreign cwd on a 320-line file: nudge printed,
  marker `bloat_pending.<session>.json` written with the unchanged schema; (4) CLAUDE.md protected and parity
  sections diffed against origin/main: identical; doc pin tests 38 passed.
- **Test Completeness Ledger:** 6 behaviours, all tested (see `shipwright_test_results.json` / F5c entry):
  scorer unchanged, hook marker write unchanged (incl. one integration row: hook end-to-end via its registered
  command), changelog heading lookup + patch target, moved tests collect and pass, CLAUDE.md pins hold;
  untested_testable 0.
- **Confidence-pattern check:** "tests pass so behaviour is preserved" was not relied on alone - the id-suffix
  comparison and the end-to-end hook probe check what green tests cannot (a test silently dropped by a split, a
  runtime import that only pytest's sys.path satisfies). F0's first full run timed out four units under host
  contention from concurrent campaign suites (no test failed); resumed on the same run id.

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** sound, behaviour-preserving; no CLAUDE.md rule dropped, protected and parity sections intact, every import path and patch target resolves; gaps next to the moves.
- **Findings:**
  - completeness, medium, fixed - stale "drift guards in test_f0_ci_parity.py" in docs/hooks-and-pipeline.md and two comments now point at test_f0_diff_coverage_parity.py.
  - completeness, medium, fixed - `verifiers/_changelog_heading.py` added to `slow_git.trigger_paths` in shipwright_test_config.json (a change there must still run the real-git changelog tests locally); this widens F0 to every unit, accepted.
  - completeness, low, fixed - evidence is a real pass of every split file and its sibling, not only matching ids (see ledger).
  - completeness, low, fixed - "sys.path order cannot fix it" kept inline in CLAUDE.md Testing.
  - completeness, low, fixed - follow-up for test_gh_stub.py filed as triage card trg-03b9b05f.
  - architecture, low, disclosed - plugin-cache sync after merge (update-marketplace.sh + check_plugin_cache_sync.py --strict) so the hook's new lib import exists in the cache; named in the PR body.
  - completeness, low, fixed - guide row now says `--force` (sh) / `-Force` (ps1).
- **Known limitations:** plugin-cache sync is a post-merge operator step.
- **Status:** 6 fixed, 1 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** take option A; guard re-exported names that tests monkeypatch and moved infra-class tests.
- **Findings:**
  - necessity, low, accepted - A over B (B freezes debt the anti-ratchet would enforce).
  - smallest-option, medium, declined - trimming the 302-line production files was considered; each split-out unit is cohesive (per-dimension scoring, marker writer, heading lookup) and a trimmed file re-crosses on its next edit; operator scope says prefer splits.
  - completeness, medium, fixed - grepped every monkeypatch/patch target in all test roots: none targets a moved name; the one patched module attribute (`changelog_checks.subprocess`) stayed (AC-3).
  - completeness, medium, fixed - no moved test is `covers_none` (grep over every destination file); only test_gh_stub.py carries the class and it is left open (AC-2).
  - complexity-cost, low, fixed - guide row verified to carry installer, Group H post-merge, glossary and rule refs; CLAUDE.md now 198 lines.
  - security, low, fixed/disclosed - hook run end-to-end through its registered `uv run --no-project` command from a foreign cwd (marker written); cache sync disclosed as above.
- **Known limitations:** none beyond the cache sync.
- **Status:** 4 fixed, 1 declined, 1 disclosed

## External Plan Review
- **Verdicts:** glm=approve · openai=revise (codex provider via openrouter keys)
- **Findings:** AC-2 literal node-id comparison (openai, high) - fixed: AC-2 now compares node-id SUFFIX multisets per original file + destinations, which is how the evidence was produced; tag-gate binding granularity - fixed: the gate matches moves by body digest (decorators included, name and path excluded), destinations carry no infra-class test, and F11 `check_test_tag_binding` runs on the commit; hook runtime import - fixed by the end-to-end probe; changelog heading purity - verified, no subprocess; CLAUDE.md headroom - 198 lines; inventory count - corrected (three changelog + twelve others).

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-11-30-compliance-hygiene/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed (option A).
- **Findings:** glm low - eleven splits in one PR is a large review surface; batching optional - kept as one PR (mechanical moves, one scope card).
- **Reconciliation:** the mini-plan's alternatives (baseline entries, trimming, splitting test_gh_stub.py now) match the reviewers' reading; no objection holds.

## External Code Review
- **Verdicts:** openai=revise · glm=(no verdict line; findings below)
- **Findings:**
  - openai, medium - docstring edit in `test_suite_coverage.py::test_gate_argv_mirrors_the_ci_composite_action` - kept: a docstring-only reference fix (it named the file the pinned tests left); the test-tag gate's body digest drops the leading docstring, so the test's identity and assertions are unchanged. AC-2's "unchanged" is about decorators and executable body.
  - openai, medium - AC record not in the diff - the review diff excluded `.shipwright/`; the record exists (`.shipwright/planning/iterate/iterate-2026-11-30-compliance-hygiene/ac-record.jsonl`, one `unchanged` item). Disclosed: it was frozen after the split was drafted (the draft preceded the planning artifacts in this run), not before the first code edit; F11's order check is warning-only and the whole run lands as one commit.
  - glm, high - `_classification_label` now calls `_bb.classify_md` instead of the hook's `_md_classification` - rejected as a behaviour change: `_md_classification` is a one-line wrapper (`return _bb.classify_md(file_path)`), so the call is identical; the moved module cannot import from the hook without a cycle.
  - glm, medium - module `pytestmark` of `test_suite_gating_apply.py` - verified identical to the original module's (`covers("FR-01.11/AC57")`).
  - glm, low - blanket ci.yml skipif in `test_f0_diff_coverage_parity.py` - identical to the original module's `pytestmark`; behaviour unchanged.
  - glm, low - imports dropped from trimmed originals - ruff (F-rules) clean and every trimmed file passes on its own.
  - glm, low - plugin-cache sync before the hook's new import exists in the cache - disclosed, post-merge step in the PR body.
  - glm, low - `test_single_session_waiting_cli_hook.py` relies on the sibling import putting `scripts/lib` on the path - same pattern as the existing `test_single_session_waiting_u6.py`; kept.

## External Code Review (re-run on 8d1778a07, after the merge of origin/main)
- **Verdicts:** openai=revise · glm=approve
- **Findings:**
  - openai, medium - `behavior_snapshot` imported its verdict sibling by a bare name from an appended path, so another
    module of that name earlier on `sys.path` could win - fixed in the follow-up commit: a package-relative import when
    loaded as `scripts.tools.*` / `tools.*`, the script's own folder only in script mode (also the code-reviewer's low).
  - openai, medium - private names no longer bound in `control_grade` (`_score_dimensions`, `_ratio`,
    `_DIFF_COV_PENALTY_FACTOR`, `_DIFF_COV_FLOOR`) - declined: no reference to any of them exists in any root
    (grepped by this run, the spec-, code- and doubt-reviewers); only the documented `_DIFF_COV_WARN_THRESHOLD` is
    re-exported.
  - openai - AC record frozen after drafting - disclosed above; re-frozen append-only for the three added splits.
  - glm, low - `bloat_marker_write` needs `shared/scripts` on the path - same contract as every `lib.*` module; the hook
    sets it. Kept.
  - glm, low - `subprocess` in `test_fr_table_shape_convergence.py` - still used there (ruff clean). No change.
  - glm, low - "214 -> 199" in the Design row - corrected to 198.
  - glm, low - import-order comment in `test_single_session_waiting_cli_hook.py` - already present on the import line.

## Doubt Review (on d85d4ec7f)
- Five claims disproved-as-doubts (behaviour holds in every load mode). One low residual accepted: `engine_bridge.py`
  names `control_grade.py` only to locate the compliance plugin, so local F0 selection will not reach
  `shipwright-grade` for an edit to `_grade_dimensions.py` alone (the existing `_grade_gate.py` has the same gap).
  CI runs every root on every PR; disclosed in the PR body.
