# Mini-Plan: compliance-release-hygiene

- **Run ID:** iterate-2026-12-07-compliance-release-hygiene

## Files
| File | Change |
|---|---|
| `shared/scripts/history_marker.py` | new: the one marker string for "commit history unavailable" |
| `plugins/shipwright-compliance/scripts/lib/change_history.py` | edit: render the line from the shared marker |
| `shared/scripts/tools/compliance_refresh_produce.py` | edit: refuse (`history_unavailable`) when the regenerated change history carries the marker |
| `shared/templates/shipwright-gitignore.template`, `.gitignore` | edit: `/.shipwright/planning/iterate/**/reviews.json.lock` |
| tracked `.../iterate-2026-10-28-e3-design-composes-from-kit/reviews.json.lock` | `git rm --cached` |
| `shared/scripts/tests_block.py` | edit: `residual_failures()` (used by `progression_result` too); validate `scope` |
| `shared/scripts/tools/stage_f0_evidence.py` | edit: `published_scope()` on the existing `find_published_run` / `published_*` helpers |
| `shared/scripts/tools/finalize_iterate.py` | edit: stamp `tests.scope` after the tests fold (overrides any caller value) |
| `shared/scripts/tools/record_event.py`, `lib/events_amend.py` | edit: an amendment cannot set `scope`; the original one survives a replaced block |
| changelog `references/compliance-evidence.md` | edit: the `history_unavailable` refusal |
| `integration-tests/golden/scn01_iterate.trace.json` | regenerate with a reason (the trace records the committed lock file) |
| compliance `collectors/_types.py` | edit: `WorkEvent.tests_scope` |
| compliance `_latest_suite.py` | edit: `diff` runs are never full suites |
| compliance `_rtm_capability_view.py` | edit: failing status, verdict count, `(diff run)` suffix, legend |
| compliance `_test_evidence_drilldown.py`, `test_evidence.py` | edit: status legend; full-suite note |
| compliance `skills/compliance/SKILL.md` | edit: shorter description |
| `docs/hooks-and-pipeline.md` | edit: refusal, marker, report wording |

## Work breakdown (each step test-first)
1. Marker module (both generated lines: change history and the dashboard's AI share, matched as whole lines in those
   two documents) + refusal before the content floor, with a message naming cause and fix. Test: `produce` with a stubbed regenerate that writes the real generator's unreadable
   output returns `history_unavailable`, empty payload, documents rewound, also with `allow_shrink`.
2. Ignore rule + untrack. Test: canonical rules ignore a sample lock path (`git check-ignore --no-index` in a temp repo
   built only from the template).
3. Failing status + legends. Tests through `build_rows` / the two renderers: explicit skip with residual -> failing
   status with count; no skip count -> unchanged.
4. Scope marker. Test: publish with the real `Retention`, read with `published_scope`, stamp an event; skipped unit,
   resume or gated marker -> `diff`, none -> `full`, no manifest or other run id -> absent.
5. Readers: `diff` excluded from full suites and from the half-of-largest maximum; `(diff run)` suffix; a log without
   the marker renders unchanged.
6. Skill description.

## Data model changes
`work_completed.tests.scope`: optional, `"full"` | `"diff"`. Absent = unknown. No default, no backfill.

## Test strategy
pytest, one root per process: `shared/tests`, `plugins/shipwright-compliance/tests`, `integration-tests`. No UI, no E2E browser run.

## Alternative approach (rejected)
Have the agent write `scope` into the F5 results file. Rejected: a self-declared value is not evidence, and the F0
runner already records the selection itself. Cost of the chosen path: the retained manifests are pruned to the five
newest, so a run finalizing after five other F0 runs gets no marker (absent, never wrong).
