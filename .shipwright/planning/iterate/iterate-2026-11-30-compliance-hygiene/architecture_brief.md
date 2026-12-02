# Architecture Brief: compliance-hygiene

## The problem
The compliance audit flags the repository's root agent-instruction file as over its 200-line hygiene cap, and eleven
code/test files (outside one plugin owned by a running campaign) as over the 300-line size limit without a recorded
exception. Agents read these files every session; oversize files cost context and weaken edit localisation.

## What would newly, permanently exist
Nothing new as a mechanism. This re-cuts existing files: some modules and test files are split into two (plus a few
small shared test-helper modules), and some instruction prose moves from the root instruction file into the docs it
already points to.

## Options on the table
- **A:** split each oversize file into cohesive parts and move instruction detail into the linked docs.
- **B:** record each oversize file as an accepted exception in the size baseline and leave the instruction file as is.
- **C:** trim each file just under its limit (comments, blank lines, wrapping).
- **D:** do nothing.

## Constraints that are not negotiable
- Two sections of the root instruction file must stay verbatim (the standing review-subagent request and the
  plain-language question rule); two others must stay byte-identical with the sibling AGENTS.md (parity tests).
- No rule may be dropped from the instruction file; no test may be deleted, weakened or edited.
- Nothing under `plugins/shipwright-changelog/` may change (a running campaign owns it).
