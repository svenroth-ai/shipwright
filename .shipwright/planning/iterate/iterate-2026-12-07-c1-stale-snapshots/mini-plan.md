# Mini-plan C1: stale snapshots

Three groups. Paths are repository-relative.

## 1. Dashboard: the release is its producer

- New `shared/scripts/tools/release_dashboard.py`: renders the existing dashboard, replaces the header line's
  "Session: ..." with "Release: vX.Y.Z (changelog)", writes it, stages it, appends it to the evidence pathspec.
- Called by `refresh_compliance_docs.py --stage --release` (the release's evidence step, before the release
  commit, in a hand-invoked and a dispatched release). Because the evidence pathspec is what the release commit
  names, no new pathspec rule is needed; it is also added to the dirty-tree allow list of the audit before the
  commit.
- `release_close.py` no longer writes the dashboard. `update_build_dashboard.py --phase changelog` leaves a
  release dashboard alone (no second write after the commit; the frozen replay driver of the golden harness
  still calls it).
- "Recent Changes" is capped at the 20 newest rows (rendering moves to a small lib module so the grandfathered
  file does not grow).
- Classification: `build_dashboard.md` becomes `release_produced`; it stays outside the seven-file refresh set
  and inside the list an iterate must never commit.

## 2. Untracking the handover note and the inbox view

- The two ignore lines go into the canonical gitignore template and this repository's managed block.
- This repository: `git rm --cached` in this change.
- Customer projects: new `shared/scripts/lib/local_views.py`, run right after the gitignore self-heal and the
  outbox sweep at iterate worktree setup. For each of the two paths that is tracked AND covered by the ignore
  rules: copy the current content (worktree and main checkout) to the ignored folder
  `.shipwright/runtime/untracked-views/`, then `git rm --cached` (the file stays on disk). It stages only and
  prints a warning naming the files and how to keep them tracked. It never commits and never uses force.
- F11 derived-snapshot gate: a path that the branch DELETED (present at the merge base, absent at the commit)
  and that the ignore rules cover is not an offender.
- Not undoing the untrack: `restore_derived_to_head` and `stash_run_written` skip a path staged for deletion
  and ignored. A real merge refuses while any deletion is staged, so `integrate_main` sets a staged untrack
  aside before the merge and stages it again afterwards, keeping the bytes. The churn resolver resolves a
  modify/delete conflict on these two paths as "untracked", and the regeneration staging skips ignored paths
  (git add of an ignored path exits 1).
- Group E's registry drops the two paths; the traceability matrix and compliance dashboard link the tracked
  backlog file `.shipwright/triage.jsonl` instead of the inbox view.

## 3. Dead files

Delete `test_status_overrides.md` (no reader) and the empty `known_issues.md` (its producer recreates it).

## Known cost

The first pull of the untrack commit removes the two files in another checkout (git behaviour for a path the
incoming commit deletes). They are views: producers rebuild them, git history and the spare copy keep the text.

## Alternative considered, rejected

Committing the untrack automatically in a customer repository: rejected, a commit there is an ask-first action.
Only documenting the `git rm --cached` command: rejected, the files would stay stale in every existing project.

## Tests

Unit and real-git tests per behaviour; golden traces follow (brief frozen-change row FC-3); changelog and
shared test roots through F0.
