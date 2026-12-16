# F5c — Record iterate entry (file-per-iterate)

Run **one script** that writes the entry file, handles legacy-array
migration (if this project still carries an `iterate_history` array in
`.shipwright/config/shipwright_run_config.json`), enforces retention, and records any
quarantined legacy rows for operator review:

```bash
uv run "{shared_root}/scripts/tools/append_iterate_entry.py" \
  --project-root "{project_root}" \
  --run-id "{run_id}" \
  --entry-json '{
    "type": "{feature|change|bug}",
    "complexity": "{trivial|small|medium|large}",
    "prior_source": "{keyword|history|default}",
    "branch": "iterate/{short-description}",
    "spec": "{path to iterate spec or null}",
    "tests_passed": true,
    "adr": "{run_id}",
    "test_completeness": { ...the F5 ledger block; at trivial {"status": "n/a", "reason_code": "trivial-auto"}... },
    "surface_verification": { ...the F0.5 block... },
    "declared_removals": [ {"path": "...", "reason": "..."} ],
    "exemptions": {"count": 0, "items": []},
    "risk_flags": <JSON list of every risk flag this run carries (Stage-1 plan + Step 3.4 re-check), e.g. ["touches_auth"], or [] when none>
  }'
```

**Add `--blocks-from-results`** and leave `test_completeness` and `surface_verification` OUT of `--entry-json`:
the tool copies both from this run's `iterate_latest` (written by `build_test_results.py` at F5, the run id must
match) and refuses an `--entry-json` that also carries them. The three-block carry described below then happens
in code, not by retyping.

**`risk_flags` (always write it; `[]` means "recorded: none").** The durable copy of the run's
self-reported risk flags, so the small-run code-review trigger (`check_cascade_trigger`) does not depend
on `plan.json` / `risk_recheck.json` still being there. A run with none of the three (this list, the
plan, the re-check) recorded nothing — and F11 reads that as *unknown*, i.e. the trigger fired, never as
"no flag". The diff-recomputed flags (`cross_component`, CI paths) need no entry here.

**`exemptions` (always write it; `{"count": 0, "items": []}` when none — an entry without it prints
`not recorded (legacy entry)`, never `0`).** The test-tag gate (`check_test_tag_binding`) reads its
`test_exemption` items: scope `<file>::<test>` (one test, never a file or a glob), code
`fixture-or-helper` (pytest does not collect the function) or `mechanical-refactor` (body changed
only by renamed identifiers), or `tag-misfit` (scope `<file>::<test>::FR-xx.yy`: a requirement tag the test carried at the merge-base and no longer carries; accepted only with the code-reviewer's verdict, `tools/record_misfit_pass.py verdict`); the gate verifies each against the code. One item per exemption any gate
accepted this run (a per-test exemption such as an untagged test; a review closed `not_run` is not one — it carries its own `reason_code` in `reviews.json`): `{"kind": "<an exemption family - today only test_exemption>", "scope": "<path or path::name, project-relative>",
"reason_code": "<code from that family in shared/scripts/lib/reason_codes.py>"}`; `count` MUST equal
`len(items)`. Free text is not a reason: `append_iterate_entry.py` refuses an unknown family or code,
an absolute or `..` scope, or a count that disagrees, and F11 (`check_exemption_record`) re-checks it.

**A test that proves no requirement is a declared class, not an exemption.** Python `@pytest.mark.covers_none("tooling")` (or `"infra"`), TS/JS `// @covers-none tooling` on the line above the test, in a file named exactly in the repo catalog `.shipwright/config/shipwright_test_classes.json` **as it stood at the merge-base** (an entry added in the same change grants nothing; add it in its own earlier merge). Every classed test also goes into the recorded set `.shipwright/config/shipwright_classed_tests_baseline.json` with a written reason (a rename is a `moves` entry, a removal a `retired` entry; a swap is refused, `check_classed_set_ratchet`). The traceability report then lists the test under its class (`classed_tests`) and under no requirement.
F12 and the PR body print the count (`exemption_summary.py`).

**The complete test snapshot is mandatory input, not another field in
`--entry-json`.** Before changing the summary store, the tool reads
`.shipwright/config/shipwright_test_results.json` once as bytes, requires unambiguous UTF-8 JSON
with an object-valued `iterate_latest` whose canonical `run_id` equals
`--run-id`, and fails closed on missing, malformed, unattributed or foreign
content. It installs those exact bytes (no reserialization or newline
conversion) as `.shipwright/agent_docs/iterates/<run_id>.test-results.json`.
The managed root `.gitattributes` marks this pattern `-text`, so staging under
`core.autocrlf` cannot normalize CRLF bytes; F11 compares the committed Git blob
to the working artifact and fails if that protection is absent or ineffective.

The evidence file is immutable: an identical retry is a no-op and different
bytes at the same run name are an error. A fix round that changes code re-runs F5 and calls the tool again with `--replace --blocks-from-results` (the pins and run config are validated before the swap; a failed call must be repeated, never ignored), which swaps this run's own entry and evidence while the evidence is not yet on the default branch (`runner-fix-rounds-and-gates.md`). The evidence rename happens before the
summary write under the existing F5c lock. A crash can therefore leave only an
attributable evidence file; the next identical retry completes the summary. A
legacy summary-only state can likewise be repaired from a valid current-run
snapshot. The reverse ordering is forbidden because a summary without its
required evidence would look finalized. Under `--replace` a failed entry write puts the previous evidence bytes back and entry blocks that differ from the evidence being installed are refused; only a kill during the write itself can leave the two out of step, so a `--replace` call that did not exit 0 is repeated before anything else.

**`prior_source` records WHERE this run's Stage-1 estimate came from** —
verbatim from `classify_complexity`'s `signals.prior_source` (`keyword` = a
scope word matched, `history` = the capped history prior decided it, `default` =
cold start). Additive and optional: `append_iterate_entry.py` splats
`--entry-json` with no allowlist, so nothing in the writer changes, and readers
ignore keys they do not know.

It exists because the complexity ladder could not previously be *audited*. The
store records the final complexity but never why it was chosen, so "the prior
decided 84% of runs" was unmeasurable in either direction — before or after the
2026-07-31 cap that moved the fall-through to `small`. With this field the
no-keyword share becomes countable, and the better calibration (median over
keyword-classified runs only, so history cannot feed on its own output) becomes
implementable once ~20 entries carry it. Until then `complexity_history.py`
deliberately does not filter on it — a filter over zero qualifying entries
would return no prior at all and drop the fall-through to bare `trivial`.

**`test_completeness` is owed at EVERY complexity.** A trivial run is no longer
skipped by F11: it carries the one recorded default row
`{"status": "n/a", "reason_code": "trivial-auto"}` here (the same code it closes
its unperformed review passes with — `iteration-reviews.md`), and fails without
it. The code is refused above trivial.

**Carry the three evidence blocks here, not only in
`.shipwright/config/shipwright_test_results.json`.** An iterate does not commit that file, so the copy
a worktree is checked out with is `HEAD`'s — `main`'s, i.e. the PREVIOUS run's
evidence sitting in this run's worktree, shaped exactly like this run's would be and
separable from it by nothing but `run_id`. (F11's integration used to *rewind* it
mid-run on top of that; trg-ad29a709 now carries the bytes across the merge instead,
which closes that route and not the one above.) `check_test_completeness_ledger`,
`check_surface_verification` (`verifiers/surface_check.py`) and the silent-revert declaration reader now refuse
a block that does not name the run being verified, and all three read this
per-run entry FIRST. The entry is not a derived snapshot, so the restore cannot
reach it.

`declared_removals` matters most of the three and is the easiest to forget: it
is the only one whose loss *blocks* rather than merely failing to catch. A
removal you declared at F5 that the restore then rewinds is a removal the F11
`no silent revert` gate will report as undeclared — with your reason sitting in
a file that now describes another run. Write it here and it survives.

If you skip them, the gates are still satisfiable — but only for as long as the
branch never falls behind, and the repair after it does is "re-run F5 and read
the numbers again". Writing them here once is the durable form.

Writes: `.shipwright/agent_docs/iterates/<run_id>.test-results.json` (exact,
immutable bytes) followed by `<run_id>.json` (atomic, under the same file lock).
F11 verifies the evidence is valid, attributed and committed; F6's existing
directory-level add stages both while root `.shipwright/config/shipwright_test_results.json`
remains excluded. `run_id` and `date`
are added by the tool itself (canonical ISO-8601 UTC `...Z` form) —
do NOT set them in `--entry-json`.

On first call against a project with a legacy `iterate_history` array,
the tool migrates every row into its own file; invalid or duplicate
legacy rows land in `.shipwright/agent_docs/iterates/_quarantine/` and
the count is recorded on run config as
`_iterate_migration_quarantined_count` so the handoff + verifiers
surface it.

Retention: keep **approximately** the 200 most recent entry files per project
(sorted by ISO date, run_id tiebreaker) — not exactly 200. This is a **bounded
window, by design** — on a full directory each append evicts the oldest entry
file (a tracked `git rm` in the same commit). The evicted run is **not** lost:
it survives in git history and, permanently, in the append-only
`shipwright_events.jsonl` (`work_completed` events are never evicted).
**Consumer rule:** anything that must show the FULL iterate history (e.g. the
WebUI Mission Requirement artifact) reads `shipwright_events.jsonl`, NOT this
directory — `iterates/<run_id>.json` is a 200-run recency cache, not the
historical record.

**Why "approximately," not "exactly."** Retention is computed per-worktree
from whatever is on disk when the append runs. Two iterates built in
independent worktrees off the same `origin/main` tip each evict the same
oldest entry (identical base set, deterministic sort) and each add their own
new one; a git merge resolves the shared eviction as an agreed delete/delete
and both adds as unrelated new files, so the merged directory can land one
entry over cap per branch that overshot together in the same merge. This is
bounded and self-healing — the next append anywhere reads the full merged
directory and trims the unpinned window back to the cap — not an unbounded
leak. See
`append_iterate_entry.py`'s `ITERATE_RETENTION` comment and
`test_retention_merge_overshoot.py` for the mechanism and reproduction.

**Cap history.** The cap was 50 until 2026-09-12, when it was raised to 200
for headroom: the self-heal above was modeled and tested against roughly 2
concurrent overshooting branches, and by 2026-09-12 iterate-branch
concurrency had grown well past that — main's unpinned count was
persistently sitting at or just above the old cap, so different branches
were pruning different other-run entry files as a side effect of unrelated
PRs. See that date's ADR amending
`iterate-2026-08-15-retention-cap-parallel-merge-retention-approximate.md`.
**Revisit trigger:** if the unpinned count on `origin/main` is observed
approaching ~150, or the cross-run pruning symptom above recurs, that ADR's
declined alternative — moving retention to a main-only post-merge step
instead of computing it per-branch — should be re-evaluated rather than
raising the cap again.

The 200-entry retention applies only to compact `<run_id>.json` summaries. A
project may set `iterate_retention_pins` in `.shipwright/config/shipwright_run_config.json` for
named summaries that must remain reachable; retention evicts unpinned entries
first and retains up to ~200 unpinned summaries (see above) in addition to
those explicit pins.
`<run_id>.test-results.json` is immutable per-run evidence and is never deleted
by F5c retention; pruning it would recreate the evidence loss this artifact
exists to close.

Note: the commit hash is intentionally NOT stored here. Look it up in
`shipwright_events.jsonl` by `run_id` (F7 records the real commit
hash there). This omission is what lets F5c run pre-commit in a
single atomic F6.
