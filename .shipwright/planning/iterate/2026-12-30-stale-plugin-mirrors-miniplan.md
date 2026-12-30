# Mini-plan: stale-plugin-mirrors

## Files
- NEW `shared/templates/hooks/cache_release_refresh.py` (stdlib-only; release reading, link re-point, staleness,
  overlay with manifest last, shared release stamp), vendored into every hook-bearing plugin's `scripts/hooks/`.
- EDIT `shared/templates/hooks/ensure_shared_cache.py` + vendored copies: call the helper; fail-open import like the
  lock helper. The file is grandfathered over its size limit and must not grow.
- EDIT `shared/tests/test_ensure_shared_cache_vendored.py` (new helper covered), NEW
  `shared/tests/test_ensure_shared_cache_release_refresh.py`, `docs/hooks-and-pipeline.md`, `spec.md`.

## Steps
1. Failing tests: unit tests for each acceptance criterion, plus one subprocess test that runs the real hook over a
   fake `~/.claude/plugins` tree holding an old and a new release (symlink case on POSIX only).
2. Helper module, then wire it into `_heal_plugins` and `main`.
3. Vendor, extend drift test, update the hooks document.

## Test strategy
pytest in `shared/tests`; symlink tests run in WSL and CI (Linux).

## Alternative approach
Compare file contents of every mirror and of `shared/` against the source on each session start. Rejected: reads
every file once per session, and for `shared/` follows the clone even when the plugins have not been updated, which
creates the same version mix in the other direction.
