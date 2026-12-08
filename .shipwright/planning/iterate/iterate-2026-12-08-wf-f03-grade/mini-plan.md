# Mini-plan: a typed github.com address is the first consent (finding F-03)

## Problem
For a github.com address given as the target, enrichment is on by default, so the
private-repository flag works alone. The help text said it requires the network flag.

## Plan
Operator decision at gate 1: behaviour stays, the texts say so.
1. Acceptance criterion FR-01.18/AC08 and the requirement row name the typed address as the first consent.
2. Help text, skill text, guide and the policy docstring say the same.
3. A test that names the criterion drives both runs through the real policy: no flag asks only the
   visibility; the private flag alone enriches.
4. Promise list anchor and campaign export follow the new criterion text.

## Alternative considered
Require both flags for a web address. Rejected by the operator.

## Out of scope
The safety reference sentence about gating (findings F-14 and F-17), the owner/name shorthand (F-15).
