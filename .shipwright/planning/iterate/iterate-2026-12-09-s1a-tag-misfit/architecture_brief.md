# Architecture brief: lost test-to-requirement links in the F11 tag gate

Context: F11 checks that tests an iterate adds or edits name a requirement. It sees a tag go only when the test becomes untagged. Other ways a (test, requirement) link disappears (swap, dropped second tag, deleted test) are not seen.

Options:
- A. Extend the existing gate with a pass that diffs the (test, requirement) links of the two regenerated manifests; accept a loss only with an author exemption plus a code-reviewer verdict record, and an operator record for coverage holes and large losses.
- B. Do nothing in the gate; rely on the coverage ratchet that reports uncovered requirements.
- C. Forbid any tag removal outright (no exemption path).
- D. Let an AI reviewer judge every removal in free text with no recorded structure.

Constraints: code decides, AI only judges; no free-text satisfaction of a gate; files must stay under the 300-line cap; no second mechanism beside the existing `covers_none` correction rule.
