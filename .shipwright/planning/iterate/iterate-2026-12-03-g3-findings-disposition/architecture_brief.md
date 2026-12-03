# Architecture brief: answering every finding of a conversion campaign

## The need
A campaign's findings report (about 180 findings, some in tables, about 80 as list items) has no uniform place that says what became of each finding. The campaign's final report must refuse to close while findings are unanswered, and must be able to list them.

## Options (no reasons given)
1. Do nothing: findings stay prose; the final report cannot count open ones.
2. One answer line per finding in the same file, a small fixed set of values, and a read-only checker that lists findings without one.
3. A disposition column added to every findings table, plus the same for list items.
4. A separate JSON register keyed by finding id, checked by the same tool.
5. Use the triage log (one card per finding).

## What exists already
The triage log and the follow-up campaign briefs; a verifier registry (advisory warnings) in the finalization checks.
