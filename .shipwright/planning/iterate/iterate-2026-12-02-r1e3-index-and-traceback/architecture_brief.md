# Architecture brief: R1e-3 (index read, two-copies answer, literal guard)

**Problem.** Three gates still answer a faulty or half-moved baseline wrongly: `rel_at` for the working tree prefers the new copy without the two-copies check; the pre-commit `--staged` check reads the bloat baseline from the working tree, so a staged deletion with the file on disk passes; two copies on disk end `anti_ratchet_check` in a traceback. R3 moves the files, so each is a live failure there.

**Decision under review.** `rel_at(commit=None)` follows `path()` (raises on two copies; the CLI exits 3). `--staged` reads the baseline from the git index (what a commit carries); absent-from-index fails closed only under `--require-baseline`, otherwise the working tree answers as before. Two copies on disk are a fix text and exit 1. A regex tripwire test forbids `<rev>:shipwright_<name>` literals in `shared/` and `.github/`.

**Alternatives.**
1. Document why `rel_at(None)` differs from `path()` and keep it: rejected, the CI step would read a copy the gate beside it refuses.
2. Make `--staged` fail closed whenever the index has no baseline: rejected, a consumer repo with an untracked baseline would lose its gate silently differently; the strict mode exists as `--require-baseline`.
3. Skip the literal guard: rejected, the old shape returns easily (`git show <sha>:shipwright_x.json`) and reads the stub after R3. The guard is a cheap tripwire, not a proof.

**Question for the reviewer.** Is reading the index (not the working tree) the right meaning of `--staged` for the baseline, given that an edited but unstaged baseline no longer excuses a staged ratchet?
