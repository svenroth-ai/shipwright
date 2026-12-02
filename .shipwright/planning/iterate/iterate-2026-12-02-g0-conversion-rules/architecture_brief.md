# Architecture brief: where the conversion rules live

Question: the 26 conversion rules sit in a planning brief that campaigns read but is not a normative home. Where should they live?

Options:
1. Leave them in the programme brief and only point to them.
2. One normative document in `docs/` (monorepo only).
3. Two documents: a general set in `shared/prompts/` (reaches customers through the plugin cache) and a monorepo-only set in `docs/`, with a test pinning the id set.

Smallest thing that would do: option 2 or 3; nothing new is permanent beyond two markdown files and one test.
