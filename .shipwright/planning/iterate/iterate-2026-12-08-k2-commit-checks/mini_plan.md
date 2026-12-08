# Mini plan: K2, monorepo commit checks

## Shape
- `scripts/commit_checks.py` (stdlib, no dependencies) holds every rule; `scripts/hooks/commit-msg`,
  `scripts/hooks/pre-commit`, one `ci.yml` step and `scripts/verify_local.py` only call it.
- `message` (commit-msg hook): first line is `type(scope): summary`. Exempt: merge in progress, `Revert "`,
  `Reapply "`, `fixup!`/`squash!`/`amend!`, `Release vX.Y.Z`.
- `landed` (CI, verify_local): the one line the squash merge puts on main. Commit count over the PR range,
  merge commits counted: one commit = its subject, several = the PR title (CI: env values from the event;
  locally `gh pr view`). Autosquash markers and merge subjects do not pass; `dependabot[bot]` does.
- `staged` (pre-commit): no `.env`, `.env.*`, `*.env` (example/sample/template/dist pass); a new `.sql` file
  directly in the profile's `migrations.dir` (default `supabase/migrations`) needs
  `_rollback/<name>_down.sql` in the index; a `*_down.sql` in that folder is refused. Deletions pass.
- Exit codes: 0 ok, 1 violation, 2 the check could not read what it needs. Hooks and CI fail closed.
- Rule checked against 4174 non-merge PR commits of the repository's history: 17 refused, all hand-written.

## Deviation from the brief
The brief asks for a "CI check on PR commits". Approved by the operator (2026-12-08, chat), answer "ja" to:

> "Soll ich K2 so umbauen (Prüfung der Zeile, die auf main landet, statt aller Zwischen-Commits,
> abweichend vom Auftrag) und die Änderung an .github/workflows/ci.yml in deinem Namen als freigegeben
> eintragen: ein Prüfschritt bei Pull Requests, keine neuen Rechte, Schlüssel, Fremdbausteine oder
> Auslöser?"

The repository merges by squash only, with `COMMIT_OR_PR_TITLE`: intermediate commits never reach main.

## Tests
Real git repositories for ranges, trial merges, renames and deletions; the installed hooks end to end; the
workflow step's shape; local behaviour without `gh`.

## Accepted limits
- A pull request title edited after the CI run is not re-checked (no `edited` trigger, no API read).
- Locally the title is read with `gh`; without an open PR or without `gh` it is not checked.
- The staged-file checks have no CI counterpart; the checks do not reach consumer projects. Backstops for a
  committed `.env`: `.gitignore`, the host's secret scanning with push protection, and Gitleaks in the
  security workflow.
- This repository has no migrations folder, so the rollback rule is proven by tests and guards nothing live
  here.
- The merging person can rewrite the squash message; a direct push to main is not checked.
- The CI step runs the pull request's own copy of the script.

## Landed-line evidence
Last 500 first-parent subjects of main through the landed rule: 2 refused, both hand-written branch-name
titles. The dependency bot's PR author on this repository is `dependabot[bot]`.

## External code review dispositions (glm approve, second reviewer revise)
| Finding | Disposition |
|---|---|
| A title edited after the run is not re-checked (high) | accepted limit, approved shape: AC11 holds for the title as it stood when the check ran |
| Migrations folder is read from the working tree, paths from the index (medium) | accepted limit: needs an unstaged profile edit; this repository has no migrations |
| `commit.cleanup` / `--cleanup` are not read by the message hook (medium) | accepted limit, named in the code; only default cleanup is judged |
| Unreadable profile falls back to the default folder (low) | rejected: noted on stderr, and the profile read is stdlib-only (checked under `uv run --no-project`) |
| Missing `origin/main` refuses locally (low) | rejected: no verdict is not a pass; the message says to fetch |
| Unexplained test variable (low) | accepted and fixed with a comment |
