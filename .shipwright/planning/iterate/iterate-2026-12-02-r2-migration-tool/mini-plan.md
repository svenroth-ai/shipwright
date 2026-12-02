# Mini-plan: R2 migration tool
1. `lib/root_files_plan.py` decides read-only: per registry file move / drop identical twin / already moved / refuse; stub rules; derived and retired rows.
2. `lib/root_files_gates.py`: flip version, plugin version (shipwright-run), ignore probe, operator statement, quiet repo.
3. `lib/root_files_apply.py` moves (git mv or rename), run config after every other file, stub last (exclusive create, must be staged), `@import` rewrite (staged).
4. `tools/migrate_root_files.py` CLI: dry run by default, `--apply`, `--reverse`; exit 0/1/2.
5. `docs/migrations/root-files-into-config.md`, CLAUDE.md wording, BRIEF item 20; two guards learn the new files.
Tests: 28 in `shared/tests/test_migrate_root_files.py` (dry run, apply, interrupted, twins, symlink, stub kinds, gates, reverse, imports, ignored files, order).
Goal: the migration tool, its rollback and its page exist and are tested BEFORE R3, so R3 needs no design decision.
Reason: BRIEF 4.1, 4.6, 4.7 (3, 4), 14; R3 flips the writers and must not invent the mover.
Reference: campaign root-files-into-config, R2.
Catalog gap: FR-01.11
Decisions: dry run by default; the run config moves last and the stub is created last; a reverse needs the same operator statement; the version that counts is the shipwright-run plugin; derived test_results is deleted at the old place, not moved.
