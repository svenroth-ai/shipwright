# Mini-plan G0: conversion rules as normative documents (small)

Goal: move P1-P24, P7a, P17a (26 ids) from the programme brief section 1 into two files, so each rule lives in exactly one.

Work:
1. `shared/prompts/plugin-conversion-rules.md`: the 18 general rules, faithfully shortened, repo-internal paths removed.
2. `docs/plugin-conversion-rules.md`: the 8 monorepo-only rules (P12, P14, P15, P16, P21, P22, P23, P24) plus compact summaries of programme sections 2, 4, 5 (those stay normative in the programme brief).
3. Amend the programme brief with a pointer and the decision-5a amendment note; link both docs from `docs/building-skills-plugins-agents.md` and one line in `CLAUDE.md` Context (199 of 200 lines).
4. A test pins the id set, the split, no overlap, the links and the line caps.
5. New AC FR-01.11/AC71 (added to the adopted spec), changelog drop, decision drop.

Classification: general = rules whose meaning holds in any repo with the plugins installed; monorepo-only = rules that name this repo's CI jobs, verify_local, ADR numbers, FR catalog cuts, e2e-webui, or measurements.
Risk: a rule shortened unfaithfully (spec reviewer compares rule by rule); a rule lost (test).
