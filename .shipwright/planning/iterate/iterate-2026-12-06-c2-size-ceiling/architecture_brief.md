# Architecture brief: C2

**Change.** The docs every agent loads before working (`conventions.md` 359 KB, `architecture.md` 180 KB, `decision_log_index.md` 142 KB today) exceed what one Read call returns and nothing reports it. We need one fixed size ceiling that is reported to the agent, and that a project can make blocking.

**Options (reasons withheld).**
1. Do nothing: rely on the distillation units (B2-B4) and A4 to shrink the docs.
2. A byte ceiling in the shipped `conventions.json`, measured by a small stdlib tool the iterate context loader calls; report only by default, blocking per project in the project's own iterate config.
3. Extend the existing line-based `check_mandated_load_coverage.py` (2,000 lines) to these docs instead of a byte ceiling.
4. A new F11 verifier that fails an iterate whose diff grows an over-ceiling doc.

**Constraints.** `conventions.json` ships to every project, so a blocking default there would break consumers: default must be report only. The project override must live in a project-owned file that does not ship. Repo-side docs are over the ceiling today, so blocking cannot be on in this repo until the distillation (B4) has run. Harness Read limit is knowledge, not a repo fact.
