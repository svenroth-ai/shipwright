# Mini-plan: G13 wave and report (campaign dfp-binding)

Goal: one removal unit `Wt-T-nn` per test the panel resolved `remove`; the unit can delete the test only when a code check on the current main branch still agrees; the final report shows what happened, recomputed from the merged tree.

## Work breakdown

1. `lib/conversion_ids.py`: the one place for unit and row id shapes (`F-nn`, `W-nn`, `T-nn`; `Wf-`, `Ww-`, `Wt-`). The lock-exempt patterns stay `Wf`/`Ww` and `F`/`W` only. Consumers: unit builder, wave checker, stop function, final report, wave command.
2. `extend`: when `Tq` is merged and its sealed record passes, copy the record to the campaign directory, bind its hash in the resolved answers, build one `Wt-T-nn` unit per `remove` row (after `Tz`), in the same recoverable append. A failed or absent `Tq` yields no removal unit. Resume rebuilds the units from the hashed copy and compares it with the merged record.
3. `check --unit Wt-T-nn` (new modules): base is always the remote main ref (refreshed first), HEAD must contain it (so HEAD is the merge tree). Read from git only. On the base tree run the eligibility evaluator for this one test (other candidates are not assumed gone); the test falls to `later` unless it is still a candidate, its dossier (source and criteria) is unchanged, its file, conftests and test helpers are unchanged apart from other tests, it is not frozen, locked or on `orphans.json`. A removal is refused unless the change removes exactly that test (static id set, the file's remaining code equal apart from imports only it used), every plugin module it reached keeps a running test on HEAD, only an allowlisted set of paths changed, the AC record holds `unchanged` only, the removal row is written, the bloat entry is handled. `later` units commit only the row with a note. Also keyed on: `Tq` merged, the record equal to the one `Tq` merged, ledger reservation behind each outside vote, `Tz` merged and in the base, closure ok.
4. Fix found on the way: the evaluator read promise locks under the wrong key, so a promise-locked test was not seen as locked.
5. Final report: classes at T0's merge and on the merged tree now (both recomputed from git), bound / unbound / removed / later, every removal and fall to `later` with its reason, reverted removals shown as their own outcome (the row is read from the unit's merge commit), plus the approved deltas each merged unit added with their authority.
6. Unit template, orchestrator reference (re-run the check before merging a `Wt` pull request), rules documents, one new acceptance criterion.

## Tests

Fixtures only, no provider call: each refusal and each fall to `later`; one id of every kind through every consumer; a lock trip in a `Wt` unit stops; lifecycle (T0, Tq, gate 1, wave, `Wt`, closure) with one eligible removal, one protected candidate, one split vote and one removal that becomes ineligible after `Tz`; two `Wt` units for the last two tests of a module in either order; interrupted append; revert.

## Risks

The check is strict on purpose: any doubt leaves the test. Costs: a criteria edit or a conftest edit after the panel makes every removal fall to `later`.
