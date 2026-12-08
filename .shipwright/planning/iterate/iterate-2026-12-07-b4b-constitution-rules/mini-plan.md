# Mini-plan (B4b)

1. `shared/constitution.md`, ALWAYS tier: the defect-test rule after "Fix the code, not the test"; the
   check-at-source rule and the filed-or-fixed rule after "Read state from where it is authoritative".
   Text as it stood in `.shipwright/agent_docs/conventions.md`, in the constitution's bullet style (no final
   period); "card" becomes "triage item", the word the constitution already uses; "wiring call" and "real writer" are
   said in plain words (review findings).
2. Remove the three marked lines from `conventions.md`.
3. Declare the three rules in the enforcement register (`shared/config/conventions.json`, section
   `constitution`), enforcement `prompt-only (judgement)`; regenerate `constitution_register.md`.
4. `docs/guide.md` chapter 7.5: three bullets in the ALWAYS list. `docs/hooks-and-pipeline.md` restates none of
   them: no edit.
5. One acceptance criterion under FR-01.11 and a test that reads the ALWAYS tier through the register parser.

Alternative considered: put the third rule under NEVER beside "Claim all tests pass". Not taken: all three are
duties to do something, and the brief asks to keep the meaning.
