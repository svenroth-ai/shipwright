# Mini-plan: a folder and a fresh clone of one commit get the same grade (dfp-grade F-07)

## Problem

The grader reads a local folder as it lies (uncommitted and untracked files included) and reads a
remote through a `--depth 500` clone, while the history window is the newest 500 non-merge commits.
With merges the two hold different commits. Dependency licences come from installed packages.

## Plan

1. Local target: check the HEAD commit out into a throwaway repository that borrows the folder's
   objects (new `scripts/lib/snapshot.py`: `git init`, alternates file, copy of the `shallow` file,
   detached checkout). Nothing is written to the folder; its local git config does not apply.
   When that is not possible, grade the folder and say so.
2. Remote target: replace `--depth 500` with `--filter=tree:0`, so the clone holds every commit
   and the files of one commit. Same history as a full local repository.
3. Dependencies: which packages count comes from the commit; licences from what is installed in
   the named folder, as today. Scoring unchanged.
4. Report: sentences appended to the existing honest-ceiling note (no new wire field): committed
   files only; shallow copy; licences from installed packages; folder fallback.
5. Git runner: drop inherited `GIT_DIR`-style variables (a checkout must never reach the graded
   repository) and skip large-file smudging.

## Alternatives

- Filter the file list by `git ls-files`: does not cover the reused detectors, which walk the
  folder themselves, nor uncommitted edits.
- Emulate the depth cut on the local side: git has no depth-limited `rev-list`.
- Full clone for remotes: downloads every file version; large repositories would hit the caps.

## Tests

`tests/test_same_commit_same_grade.py` (FR-01.18/AC02): history window after a fetch with many
merges; dirty folder equals fresh clone; installed packages named; shallow and fallback sentences;
subfolder target; inherited git environment.

## Risks

- A server without filter support sends a full clone (time and size caps apply).
- A very long history makes the treeless clone bigger than a depth-500 one.
