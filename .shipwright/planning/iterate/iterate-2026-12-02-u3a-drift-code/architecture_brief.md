# Architecture brief: how to find acceptance criteria that no longer belong to their requirement

Problem: a requirement (FR) can collect criteria about a different subject over time (one real FR holds about 25 criteria on stack profiles and architecture rules next to its pipeline criteria). The existing split check looks at shared tests and files and sees nothing. We want a cheap, deterministic, advisory signal before any AI is asked.

Options
1. Do nothing; rely on the later AI reviewer (U3b) to read every FR.
2. A lexical check in code (TF-IDF over the criteria text, no new dependency) that routes only the FRs worth an AI read, as an advisory audit finding.
3. Embedding-based similarity through an external service.
4. Make the split check I10 smarter instead of adding a second check.

Constraints: pure Python, in-process, deterministic, thresholds in one config, advisory only (never red), no AI call in this unit. Adds a new audit check next to I10 and merges both into one finding per FR.
