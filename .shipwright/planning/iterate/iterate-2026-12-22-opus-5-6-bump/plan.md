Goal: Replace the pinned Opus 5.5 reviewer model identifiers with Opus 5.6 in external review config, routing, pricing and cost tables, docs and tests.
Reason: Opus 5.6 is the current Opus model (listed on OpenRouter 2026-12-21, same price as 5.5); the identity-locked review pins must track it.
Reference: operator request in the invoking prompt, 2026-12-22
AC item: {"ac": "FR-01.29.AC30", "confirmed": false, "decided_by": "code", "files": ["shared/config/external_review.json", "shared/scripts/lib/external_review_routing.py", "shared/scripts/lib/llm_review.py", "shared/scripts/lib/model_pricing.py", "shared/scripts/tools/context_cost_readiness.py"], "kind": "unchanged"}
AC decisions: [{"ac": "FR-01.29.AC30", "mode": "auto", "answer": "auto", "kind": "unchanged", "answered_via": "none", "decided_by": "code", "confirmed": false}]
