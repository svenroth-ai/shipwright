# F3a — Reflection — Capture Learnings

Apply the reflection protocol (`references/reflection.md`):

1. Review the work done in this iterate run.
2. Check: new patterns, gotchas, corrections, tool/infra insights?
3. **Decisions** (pattern chosen, convention corrected) → ADR with
   `--architecture-impact convention` (handled via F3); the one-line convention
   note is the ADR's anchor — see `references/F2.md` for the routing + compact format.
4. **Observations** (gotchas, framework quirks) → ONE compact note in the doc
   inbox, never a line in `conventions.md`:
   `write_doc_bullet.py --project-root "{project_root}" --target learnings --run-id "{run_id}" --text "- ({YYYY-MM-DD}) {phase} — {one-line rule}. [→ ADR/run_id for detail]"`
   (a single line, ≤ 600 chars). If it needs a paragraph, it is a **decision**:
   write an ADR (step 3) and leave a one-line note.
5. **Cross-project insights** → save Claude Code feedback/project Memory.
6. If no learnings: skip — do not force entries.
