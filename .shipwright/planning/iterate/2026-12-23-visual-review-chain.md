# Iterate Spec: visual-review-chain

- **Run ID:** iterate-2026-12-23-visual-review-chain
- **Type:** bug
- **Complexity:** medium (cross_component: a hook changes)
- **Status:** implemented

## Goal
Make the visual delivery review usable end to end: a campaign runner can start the reviewer (#1347), a refused
verdict says why and the limit is known beforehand (#1350), and the browser setup leaves a project whose type
check still passes where Node types are installed (#1348).

## Root causes
- #1347: `runner_spawn_guard.ALLOWED` predates the visual gate and lacks `visual-reviewer`, which the runner
  brief makes binding. The deny text also advises `not_run` + 3f-bis, which does not cover a visual review.
- #1350: `_note()` caps text at 500 characters; the reviewer prompt does not say so; `_review_problem` reports
  every shape or length fault as a missing explanation or assessment.
- #1348: `browser-verify.ts.template` imports `playwright`, the setup installs `@playwright/test`; the two event
  callbacks are untyped. The setup copies the file only when absent, so a template fix alone never reaches a
  project that already has it.

## Acceptance Criteria
- [x] The guard allows `visual-reviewer` from a runner, denies the 4th spawn, and its deny text for this
  reviewer says `status:"failed"` with `error` starting `visual_review_blocked:` and nothing committed,
  never `not_run`/3f-bis. The cap of 3 is a deliberate choice.
- [x] A refused verdict names the field and the rule (too long with the actual length and the limit, empty or
  not text, missing key, unexpected key such as `differences` on a screen without a design).
- [x] `agents/visual-reviewer.md` states the 500 character limit.
- [x] The template imports from `@playwright/test`, types `msg` and `err`, and passes `tsc --strict` with only
  `@playwright/test`, `tsx` and Node types installed.
- [x] The setup replaces a copy that matches an earlier shipped template (line endings ignored) and leaves any
  other content alone. Both outcomes are reported in `actions`, naming the file.
- [x] A test pins the current template's hash, so a template change cannot merge without listing the old one.

**Pre-build AC record (Step 2a):** restore FR-01.11/AC159, plus two added criteria under FR-01.11.

## Spec Impact
- **Classification:** modify
- **ADD:** none
- **MODIFY:** FR-01.11 (two acceptance criteria)
- **REMOVE:** none

## Out of Scope
- Raising the 500 character limit; letting the orchestrator own the visual review; moving the helper out of the
  project; installing `@types/node` into a target project (known precondition); any release.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| visual-reviewer reply file | `iterate_visual.py record` -> `validate_evidence` | JSON (schema unchanged, messages change) |
| Claude Code PreToolUse payload | `runner_spawn_guard.handle_payload` | JSON (unchanged) |

## Confidence Calibration
- **Boundaries touched:** see Affected Boundaries
- **Empirical probes run:**
  - Red first: guard denied `visual-reviewer` with the delegate advice; setup and message tests failed.
  - `tsc --strict --types node` (TypeScript 7.1.2, scratch npm project): new template exits 0. The old one also
    passes under npm because `playwright` is hoisted there, matching the issue (pnpm only).
  - Guard run as a subprocess with the runner payload: three spawns allowed, fourth denied.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence |
  |---|---|---|---|
  | 1 | runner may spawn the visual reviewer | tested | test_the_runner_may_spawn_the_visual_reviewer_its_brief_requires |
  | 2 | capped visual review says fail the unit | tested | test_a_capped_visual_review_fails_the_unit_instead_of_being_delegated |
  | 3 | hook composes as a subprocess | tested | test_a_runner_gets_three_visual_reviews_and_no_fourth |
  | 4 | refusal names field and rule | tested | test_a_refused_verdict_names_the_faulty_field_and_the_rule |
  | 5 | all faulty fields at once | tested | test_every_faulty_field_of_a_verdict_is_named_at_once |
  | 6 | over-long screen state named | tested | test_an_overlong_screen_state_is_named_too |
  | 7 | reviewer is told the limit | tested | test_the_reviewer_is_told_the_limit |
  | 8 | helper imports the installed package, typed callbacks | tested | test_the_helper_imports_the_package_the_setup_installs |
  | 9 | template change forces listing the old hash | tested | test_a_template_change_cannot_merge_without_listing_the_old_one |
  | 10 | absent helper created | tested | test_an_absent_helper_is_created |
  | 11 | untouched old copy replaced and reported | tested | test_an_untouched_old_copy_is_replaced_and_reported |
  | 12 | other content left alone and said so | tested | test_any_other_content_is_left_alone_and_said_so |
  | 13 | current copy silent, missing Node types noted | tested | test_a_current_copy_is_not_reported_and_missing_node_types_are |

- **Confidence-pattern check:** depth: the type check was run for real, not inferred. Breadth: every row tested;
  composition covered by row 3.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run pytest shared/tests/test_iterate_visual_cli.py shared/tests/test_iterate_visual_evidence.py shared/tests/test_playwright_setup_browser_verify.py -q` and, as a second root, `uv run pytest plugins/shipwright-iterate/tests/test_runner_spawn_guard.py -q`
- **Evidence path:** pytest output
- **Justification (only if surface=none):** n/a

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** root causes match the code, scope proportionate; no security or performance issue.
- **Findings:**
  - architecture/medium: deny text must fit the failed-result schema - fix.
  - completeness/medium: the fallback section contradicts the new exception; counts of "five" - fix.
  - completeness/medium: Node types are not installed by the setup - disclose.
  - completeness/medium: hash list can go stale - fix (pin test).
  - completeness/low: replaced file must be committed; docstring - fix.
  - completeness/low: name the setup test cases - fix.
  - architecture/low: same message helper for state/route; report all faulty fields at once - fix.
  - completeness/low: verification commands cover all three roots; name the integration test file - fix.
- **Known limitations:** a target project without `@types/node` still fails a strict type check on the helper.
- **Status:** 7 fixed, 1 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** build as proposed; the fingerprint list is the smallest safe way to reach affected projects.
- **Findings:**
  - complexity-cost/medium: list kept by memory - fix (test pins the current hash).
  - smallest-option/low: keep the list small and file-specific - fix (as planned).
  - completeness/medium: report edited copies - fix.
  - completeness/medium: cap of 3 as a deliberate choice, say so in the deny text - fix.
  - completeness/low: name the changed path in `actions` - fix.
  - completeness/low: Node types precondition - disclose.
  - security/low: add only the exact name - fix (as planned).
- **Known limitations:** Node types (above).
- **Status:** 6 fixed, 1 disclosed

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-23-visual-review-chain/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed
- **Findings:** warn-only instead of a fingerprint list (glm, low): rejected, untouched copies would stay broken;
  the pinned-hash test as a merge gate (glm, low): accepted.
- **Reconciliation:** both approve; no plan change.

External plan review (glm=approve, openai=revise): accepted - pin test, integration test in the verification
command, `actions` note when `@types/node` is absent, pin comment naming `_SUPERSEDED_VERIFY_SHA256`.
Rejected - a higher spawn cap (the reviewer agent spawns nothing, 3 is deliberate).
Verification command includes `plugins/shipwright-iterate/tests/test_runner_spawn_guard_integration.py`.

## Review round dispositions
- Code review (3 low, all fixed): `@types/node` also looked up in `dependencies`; an I/O error on the helper is a
  WARN action; the import hint only where the file lacks `@playwright/test`. Also: an extra viewport key is named.
- Doubt review: (1, medium) fixed - the helper is touched only after `@playwright/test` is installed and every
  failure result carries `actions`. (2) fixed - replaced via temporary file and `os.replace`. (3) rebutted -
  three visual reviews stay: the failure is closed and loud, the user can lift the guard, and the stated limit
  removes the main cause of wasted spawns. (4) fixed - `docs/hooks-and-pipeline.md` row.
- External code review (openai=revise, glm=approve): fixed - a `reject` states its reason or its field fault; key
  faults no longer hide field faults; unique temporary file. Rejected - test isolation (an autouse fixture already
  redirects the spawn counter) and the name parsing in a test (frontmatter has one `name:`).
