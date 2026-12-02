# Iterate Spec: r1e3-index-and-traceback

- **Run ID:** iterate-2026-12-02-r1e3-index-and-traceback
- **Type:** change
- **Complexity:** medium. Five small edits in the path resolver, the bloat anti-ratchet and its pre-commit call; three new test files; no file moves.
- **Status:** in progress

## Goal
Four open items of the root-files campaign that R3 must not inherit (BRIEF 12, 16): the working-tree answer of `rel_at` skipped the two-copies check; the pre-commit `--staged` check read the bloat baseline from the working tree, so a staged deletion with the file still on disk passed; two baseline copies ended in a traceback instead of the fix text; and nothing stopped new code from reading a moved file at a commit by its root name.

## Design
1. **`rel_at(commit=None)`** (`shipwright_paths`) follows `path()`: two copies or an unfinished move raise `LayoutError`. Decision (the brief asked "match it or document why not"): match it. The CI step that asks for the working-tree place sits beside gates that refuse two copies; answering one copy there would let the step read a file the gate refuses. History reads (`commit` given) keep the other rule ("a history reader reads, it never repairs").
2. **`shipwright_rel_at.py`** exits 3 (fail closed, like an unreadable commit) with the fix text on that error; the workflow already stops on a non-zero exit.
3. **`--staged` reads the index** (`anti_ratchet.load_staged_baseline`): the baseline as a commit would carry it. States: ok, absent (in neither place of the index), both (staged in both places), unmerged (an open conflict), malformed (a BOM is accepted), git (git cannot answer). `both`, `unmerged` and `malformed` fail closed; `absent` and `git` fail closed under `--require-baseline` (this repo pre-commit hook) and otherwise read the working tree as before (`git` says so on stderr). The index is read relative to the project root (`git show :./<rel>`), so a project in a sub-directory works. In staged mode the on-disk layout is checked first, so a valid staged copy cannot hide a second copy on disk. An explicit `--baseline` and `--worktree` mode are unchanged.
4. **Two copies on disk** make `anti_ratchet_check` print the fix text (`layout-error` in `--json`) and exit 1, never a traceback. The script reports through `main()` wrapping `_check()`.
5. **Literal guard** (`test_rel_at_working_tree.py`): no production file under `shared/`, `plugins/`, `scripts/`, `integration-tests/` or `.github/` reads `<rev>:shipwright_<name>.json|yaml` (any rev spelling, or an `ls-tree` line naming the file). One hit was real and is fixed: `fork_run.py` now asks `rel_at`.
6. Docs: `docs/guide.md` and `docs/hooks-and-pipeline.md` say the index read and the two-copies answer; the pre-commit comment is updated.

## Acceptance Criteria
- [ ] AC1: `rel_at(key, None, root)` raises on two copies and answers like `path()` in every healthy state; the CLI exits 3 with the fix text.
- [ ] AC2: `anti_ratchet_check --staged --require-baseline` blocks a staged deletion whose file is still on disk, in either place; the index baseline decides over an edited working-tree copy.
- [ ] AC3: A baseline staged in both places or malformed in the index fails closed; without `--require-baseline` an absent index copy reads the working tree as before.
- [ ] AC4: Two baseline copies on disk give the fix text and exit 1 in `--staged` and `--worktree`, with a `layout-error` reason in `--json`.
- [ ] AC5: The literal guard finds no production read of a moved file by its root name at a commit, and its pattern matches the shapes it is for.

## Spec Impact
NONE. The gate and the resolver answer faulty states differently; a healthy project behaves as before. The one deliberate change to a healthy flow is item 3: pre-commit judges the index, not the working tree, so a raised baseline that is not staged no longer excuses a staged ratchet (the commit would carry the old one).

## Accepted limits
- The vendored copy of `anti_ratchet_check.py` in the WebUI is stale (BRIEF 16); re-vendoring is the R1e-4 card.
- Consumer repos that call the check without `--require-baseline` still read the working tree when the index holds no baseline (a staged deletion passes there; this repo passes the flag in pre-commit and CI).
- Other readers of the working-tree baseline (`group_h`, `bloat_marker_write`) are audits or allowlists, not gates; they still raise on two copies (pre-existing, R1e-2 inventory).
- The literal guard is a regex over lines; a name assembled from parts is not seen. It is a tripwire for the old shape, not a proof.

## Out of Scope
The WebUI and leadwright cards (R1e-4); compliance merge-audit `any_fail`; `known_failures` and `ac_coverage_baseline` as sensitive paths.
