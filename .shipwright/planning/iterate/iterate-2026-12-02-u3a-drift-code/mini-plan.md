# Mini-plan: U3a drift check in code (D1-D3)

Goal: find acceptance criteria that drift away from their FR by wording alone (stdlib TF-IDF), as an advisory audit check I11.

Changes
- shared/config/ac_drift.json: the one config file for every D1/D2 threshold.
- shared/scripts/lib/ac_drift.py: tokenising, TF-IDF corpus, D1 (term burst AND an order-free second signal: leave-one-out centroid vs FR name/description; S5 change point kept as the alternative), D3 merge (one finding per FR).
- shared/scripts/lib/ac_drift_fit.py: D2 per-criterion fit to other FRs / CAP sentences / non-goal terms, plus precision/recall helper. Sweep only.
- plugins/shipwright-compliance/scripts/audit/group_i_drift.py + group_i.py: new advisory check I11 (never fail); I10 evidence reused once through group_i_clusters.splittable_full.
- Fixtures: FR-01.01..09 verbatim, webui copies and synthetic leadwright-shaped sets with seeded drift, CAP sentences. Tests: in-process, 17 + 4, about 2 s.
- Docs: hooks-and-pipeline, guide, compliance SKILL line.

Test strategy: FR-01.01 routes in order and shuffled, clean FRs do not, held-out seeds measured once, D2 precision/recall pinned as floors, dedup test with real I10 evidence.
Risks: thresholds overfit one case; held-out recall is low (documented, not tuned).
