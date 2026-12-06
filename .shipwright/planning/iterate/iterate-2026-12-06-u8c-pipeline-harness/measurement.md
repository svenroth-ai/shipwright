# Measurement: release suite, three consecutive runs on a clean tree (U8c)

Command: `uv run shared/scripts/tools/run_release_suite.py --json`, Windows native, warm uv cache, hardened offline environment. Tree: HEAD 65f5eaef1 (the code after the review fixes), `dirty: false` in every answer. An earlier set of three runs (before the review fixes, dirty tree) gave the same statuses and 1.94 to 2.11 minutes.

| Scenario | Run 1 min | Run 2 min | Run 3 min | Status (all runs) |
|---|---|---|---|---|
| SCN-02 | 0.18 | 0.17 | 0.24 | passed |
| SCN-03 | 0.46 | 0.46 | 0.51 | passed |
| SCN-04 | 0.10 | 0.09 | 0.10 | passed |
| SCN-05 | 0.13 | 0.12 | 0.15 | passed |
| SCN-06 | 0.03 | 0.02 | 0.03 | passed |
| SCN-07 | 0.25 | 0.23 | 0.22 | passed |
| SCN-08 | 0.09 | 0.08 | 0.08 | passed |
| SCN-09 | 0.23 | 0.29 | 0.27 | passed |
| SCN-10 | 0.05 | 0.10 | 0.07 | passed |
| **Suite** | **1.52** | **1.56** | **1.68** | **passed, exit 0** |

Deterministic: identical status for every scenario in all runs. Whole suite about 1.6 minutes against the 30 minute deadline; SCN-02 about 0.2 minutes against its 10 minute budget.

Not measured: a `prepare` run through the agent's shell tool (a plan reviewer asked). The suite is about 2 minutes, the changelog skill prose is frozen; recorded as an open point in the ADR spec-ref file.

Skipped tests count as red in the suite (a scenario that did not run is not green); a golden changelog test (`test_p4_decisions`, F1b) fails on Windows native on origin/main too and is covered by F0 in WSL.
