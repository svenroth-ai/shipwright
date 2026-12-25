# Iterate: campaign operation (issue #1345, items 3-5)

Complexity: medium
Type: bug

## Problem
1. A unit declared small whose wording contains a large-scope word ("rewrite") halts as
   large, and the only way on is to edit the wording.
2. After merging a unit's pull request by hand, the operator has to combine several commands,
   and nothing records that a review never ran.
3. A rejected TMPDIR gives no hint how to proceed.

## Acceptance Criteria
- A person can confirm a smaller size for an escalated unit, with a reason written into the unit
  spec. Keyword and history estimates then no longer raise it; its declared level and risk
  floors still do. Agents and campaign runners cannot confirm through the command.
- One command records a hand-merged unit: only for a merged pull request, naming whether spec
  and code reviews were completed, clearing the campaign blocker.
- The TMPDIR refusal names the way out.

## Not changed
TMPDIR rejection (security design); campaign status written to the main tree (intended).
The terminal prompt is an accident guard, not a security boundary.
