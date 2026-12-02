# Architecture Brief: the release guard knows the project's real main branch, and judges four more push forms

## The problem

While a release is in progress, a safety check stops the model from publishing a release that was not verified. That check
uses a fixed list of main-branch names, while the release tool uses the project's real default branch. A project whose main
branch is called something else (for example `production`) is not protected, and the two disagree about `master`. Four ways
of typing a push also slip past the check (the `@` shorthand, a wildcard branch pattern, pushing all tags with stray ones
among them, and building a remote tag from an older commit). Smaller gaps from earlier reviews come along: a check error that
lets a push through, a check that switches off after 48 hours although a release may wait longer for its merge, a "closed
request" mark that never clears, a merge that could act on another copy of the repository, and a broken test hook read as
"still waiting".

## What already exists here

- The release safety check (a command hook) reads the release's own state file, written when the release starts; that file
  already stores the default branch and where it came from.
- The release tool's own rule for "which branches are main branches" reads the same file.
- The release record names the verified commit; a shared rule decides whether a commit is that release.

## What would newly, permanently exist

Nothing new that runs on its own. The "main branches" rule moves into one small shared file that both the safety check and the
release tool load, so they cannot disagree again. The release plugin's maintainers keep it correct.

## Options on the table

- **A:** move the release tool's rule into a shared file and have the check read the default branch from the release's state file.
- **B:** let the check ask the remote for the default branch on each command.
- **C:** keep the fixed list and add more names to it.
- **D:** do nothing.

## Constraints that are not negotiable

- The check runs on every shell command: it must stay standard-library only, and with no release in progress it must never block.
- The release's recorded behaviour is frozen: any change to the frozen instructions or recorded traces needs an approved, cited change entry.
