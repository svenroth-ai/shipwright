# Architecture brief: how a unit's reviews are refreshed after a squash or a merge

Question: the merge-time attestation answers one yes/no and reads every review as stale after a squash, and a merge of main that only touches docs; the orchestrator then cannot see which review is stale, why, or what to type. Where does the per-review state live?

Options:
1. Change the attestation rule so a squash or a docs-only merge counts as current.
2. Refactor the attestation module so it exposes the state of each review, keep the rule, and add one new report tool plus one new library module that prints the exact record commands and previews the record commit.
3. Do nothing: the orchestrator re-runs the whole review cascade on every squash.

Smallest thing that would do: option 2; no new state, no new writer, the rule unchanged.
