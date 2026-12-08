# Mini-Plan: anti-ratchet refuses a newly oversize file

- **Run ID:** iterate-2026-12-08-anti-ratchet-new-oversize

## Rule
Candidates: every file the change adds, modifies or renames, plus every path a parent baseline lists and the
new baseline does not (so dropping an entry alone cannot turn a file into unlisted debt).

A candidate is refused when all hold:
1. a size limit applies (`limit_for`, `should_skip`) and its new line count is over that limit;
2. the new baseline has no entry for its path;
3. it is not old debt: old debt = in some parent, the same file (old path for a rename, judged with the OLD
   path's limit) was over the limit AND that parent's baseline did not list it.

"New state" is the index (`--staged`) or the tracked working tree (`--worktree`). "Parent" is `HEAD` plus
every `MERGE_HEAD` line while a merge is open (`--staged`), or the merge-base of `--base` and `HEAD` (`--worktree --base`).
An unborn `HEAD` means no parent. Copies are judged as additions.

Parent baseline: read from both known places, entries united. Absent = empty. Malformed = warning and empty,
so the commit that repairs a broken baseline is not blocked by it.

Failures: a `--base` that does not resolve exits 1. A git failure exits 1 with `--require-baseline` or `--base`,
else it is a warning (the behaviour the staged baseline read already has outside a repository).

## Files
- new `shared/scripts/lib/anti_ratchet_diff.py` (about 100 lines): parents, changed files with rename detection
  (`git diff --name-status -z -M`), line counts and parent baselines read from git, the rule. Part of the
  existing checker; a sibling module because `anti_ratchet.py` would cross 300 lines.
- edit `shared/scripts/hooks/anti_ratchet_check.py`: `--base`, run the rule (staged: always; worktree: only with
  `--base`), `unlisted` in the JSON, block text with the two remedies (split, or add a baseline entry with an
  exception ADR), exit 1; JSON `status` is `block` for `unlisted` and `error` on a git or base failure.
- edit `shared/scripts/hooks/build_bloat_diff.py`: show `unlisted` in the PR comment; no green line while `unlisted` is non-empty.
  Newly added baseline entries are already listed there by the allowlist diff.
- edit `.github/workflows/bloat-check.yml`: pass `--base` when a base resolves; a pull request without a
  resolvable base fails, so does a push whose previous tip does not resolve; a first push (all zeros) or manual
  run has no base and says so. Lines are counted as the baseline scan counts them (newline bytes).
  Each push to main gets its own concurrency group, so a quick second merge cannot cancel the first run.
- edit `scripts/hooks/pre-commit`: comment only (it already runs `--staged`).
- tests: new `shared/tests/test_anti_ratchet_check_new_files.py`, including a real `git commit` through the real
  `pre-commit` script and a real merge.
- docs: `docs/guide.md` (three places that say "advisory"), `docs/hooks-and-pipeline.md`, `CLAUDE.md`
  "Pre-commit hooks" sentence, `shared/glossary.md`, the workflow header and the module docstrings.

## Work order
1. Failing tests. 2. Library. 3. CLI. 4. PR comment and workflow. 5. Docs, spec criterion.

## Absent baseline
Unchanged: without a baseline the whole gate skips (consumer projects), with `--require-baseline` it fails.

## Test strategy
Real git repositories in `tmp_path`, the script run as a subprocess. No E2E (CLI surface, covered by the tests).

## Alternative approach
Make the existing whole-tree scan (`scan_new_crossings`) blocking. Rejected: it judges every file in the
repository, so any repository with unlisted debt would be blocked on its next commit.

## Known limits
- Rename detection is git's similarity heuristic: deleting an old-debt file and adding a similar one reads as a
  rename and stays exempt.
- `--worktree --base` judges tracked content only (CI checks out a clean tree).
- Blobs are read through one `git cat-file --batch` call, so a wide merge stays fast.
