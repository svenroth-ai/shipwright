# CI checks the commit line that lands on main

Run: `iterate-2026-12-08-k2-commit-checks`

## Deviation from the brief

The brief asked for a CI check on pull request commits. This repository merges by squash only, so only one line
reaches main: the pull request title when the request has more than one commit (merge commits counted), else the
single commit's subject. CI checks that line and nothing else.

Approved by the operator (2026-12-08, chat), answer "ja" to: "Soll ich K2 so umbauen (Prüfung der Zeile, die auf
main landet, statt aller Zwischen-Commits, abweichend vom Auftrag) und die Änderung an .github/workflows/ci.yml in
deinem Namen als freigegeben eintragen: ein Prüfschritt bei Pull Requests, keine neuen Rechte, Schlüssel,
Fremdbausteine oder Auslöser?"

## Shape

- `scripts/commit_checks.py` holds every rule; `commit-msg`, `pre-commit`, one `ci.yml` step and
  `verify_local.py` call it.
- Title, author and number reach the script as environment values from the event payload.
- Locally the title comes from `gh pr view`; without `gh` or without an open pull request the check passes
  with a note.

## Accepted limits

- A title edited after the run is not re-checked (the check holds for the title as it stood).
- The merging person can rewrite the squash message; a direct push to main is not checked.
- The CI step runs the pull request's own copy of the script.
- The `.env` and rollback checks are local only. Backstops for a committed `.env`: `.gitignore`, secret scanning
  with push protection, Gitleaks.
- This repository has no migrations folder, so the rollback rule is proven by tests and guards nothing live here.
  A rule register must not list it as enforced on real files.
- The migrations folder is read from the working tree; `commit.cleanup` and `--cleanup` are not read.
- A clone whose `core.hooksPath` is an absolute path to the main checkout resolves the hooks from there, so they
  switch on for all its worktrees as soon as that checkout is updated.
- Amending a merge commit's message is refused (git's `Merge ...` subject is judged once the merge is over).
- A branch whose only commit is a merge is refused by the local landed gate.

## Not taken

- Replacing "close and reopen" in the refusal with an empty-commit push, a CI `.env` check and an `edited`
  trigger: each changes the approved shape.
