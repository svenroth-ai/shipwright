# Mini-plan: C2 size ceiling for always-loaded docs

1. `conventions.json` gets a section `agent_doc_ceiling`: `max_bytes` 80000, `blocking` false (the shipped default, report only), the five doc paths. It ships to every project.
2. `lib/agent_doc_ceiling.py` (stdlib): `load_ceiling` validates the shipped section, `resolve_blocking` reads the project's `agent_doc_ceiling.blocking` from `shipwright_iterate_config.json` (through `shipwright_paths`; a non-boolean or unreadable file is an error, never a silent default), `measure` stats each doc and builds the `read K of N bytes` note for an oversized one.
3. `tools/check_agent_doc_ceiling.py`: JSON report; exit 0 report-only, 1 blocking and over, 2 config error; `--blocking` / `--report-only` force a mode.
4. Iterate `references/context-loading.md` step 5a calls the tool before the docs are read (no SKILL.md edit: the loader reference is the caller).
5. This repo stays report-only; B4 flips `agent_doc_ceiling.blocking` in this repo's own iterate config once the docs are distilled.
6. Tests (shared/tests): shipped default, report rows, boundary at exactly 80000, synthetic oversize fails blocking, project override, flag wins over override, bad override and unreadable config exit 2, malformed shipped section, unmeasurable doc.
7. `docs/hooks-and-pipeline.md`: paragraph in Context Loading, new key in the iterate_config row. Spec: FR-01.11 AC111.
