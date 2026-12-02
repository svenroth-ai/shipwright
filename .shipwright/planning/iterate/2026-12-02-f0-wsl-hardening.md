# F0 in WSL: hardening (maintainer tool)

- Run: `iterate-2026-12-02-f0-wsl-hardening`; intent feature, complexity small, Spec impact NONE (`tooling-only`).
- Scope: `scripts/` (f0.py, f0_wsl*.py) and `docs/guide.md` only.

## Decision

1. **Cleanup.** Each run holds a flock on `~/.shipwright-f0/locks/<repo>@<run>-<token>`. The next start reaps every run whose lock is free AND that has no process with its cwd in the worktree (test workers do not inherit the lock). Lock files younger than 2 min and `--keep` runs are skipped; own scratch is removed at the end; status `wsl-ended` on abort.
2. **`--collect`** copies fresh report files back (also git-ignored), rewrites the Linux worktree prefix (JSON/XML/lcov, as bytes, on a path boundary) and skips tracked files. Windows commands are translated conservatively.
3. **`scripts/f0.py`** is the one entry; exit 75 falls back to a native run with an honest `windows-native` result.
4. **One path block** with validated env overrides; `.wslconfig` hint.

## Measurements

Final shipwright F0 through f0.py: 18 units GREEN in 8.5 min, diff-coverage PASS. Probes are listed in the test ledger.

## Review

Spec PASS; code PASS (after fixes for env validation, scratch sweep, translate_cmd, fallback); the doubt review found the lock-inheritance gap, fixed with the cwd check and probed.
