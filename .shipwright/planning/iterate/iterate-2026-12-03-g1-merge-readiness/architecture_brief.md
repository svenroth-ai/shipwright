# Architecture brief: where the merge-readiness decision lives

Question: campaign step 3g stops on any red check, so a PR whose only red is the review check needs a human decision; and recording a merge is spread over inline shell. Where does the decision and the close live?

Options:
1. Add more shell to `campaign-mode.md` 3g (already at its line cap).
2. A new tool in the iterate plugin next to `campaign_init.py` with a pure decision module, a new reference file linked from 3g, and `close` calling the existing writers.
3. Do nothing: the orchestrator keeps stopping and the operator reads the PR by hand each time.

Smallest thing that would do: option 2; one tool, one module, one reference file, no new state and no new writer.
