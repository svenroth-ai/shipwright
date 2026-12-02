# Mini-plan U8 (small items, D113(3), D113(6), D69, D71(3)(4)(5))

1. D113(3): `aggregate_decisions` refreshes its three derived indexes through the new `lib/derived_indexes.refresh_derived_indexes`; an index is written only when its source has entries or the index already exists. aggregate_decisions.py shrinks under its 300-line cap.
2. D113(6): `release_upgrade_notes.note_for` rewrites a leading "Not to upgrade." to "Nothing is required to upgrade." and drops in-page pointers ("see ... below"); the closing "(see <page>)" link stays.
3. D69: S12a gets one extra pending drop (Changed) so its page, and therefore its frozen trace, differs from S2a.legacy's; test asserts the traces differ.
4. D71(3): `load_entry` refuses an invalid B-item regex and an unknown A-item scope with ConversionError (exit 2). D71(4): A10b reason corrected, A11 scope prose. D71(5): test for a `uv run ... prepare` line outside a fence.
5. Golden: every trace that holds an empty ADR INDEX.md moves (D113(3)); regenerated, one approved delta each (cite D113(3) / D69).
Tests: new failing-before tests per item; ruff; verify_local; F0 in WSL.
