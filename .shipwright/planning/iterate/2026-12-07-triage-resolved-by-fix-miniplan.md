# Mini-Plan: close a triage card because its fix shipped

- **Run ID:** iterate-2026-12-07-triage-resolved-by-fix
- **Type:** feature
- **Complexity:** small
- **Card:** trg-71bbdb84

## Requirement (FR-01.14, new criterion AC30)

Given a finding has been fixed by a shipped change, when the operator closes its entry as
fixed from the command line and names that change, then the entry leaves the open and
deferred lists and records which change fixed it, so it can be told apart from a finding
dismissed as wrong or unwanted; and when the same finding is reported again on a later
state of the project, it is recorded as a new entry, because the fix did not hold.

## Change

- New command `triage_cli.py resolve <id> --fixed-by <commit, PR or run id> [--reason NOTE] [--json]`.
- Allowed from open and deferred entries; anything else is refused (exit 3), nothing written.
- A resolved card does not silence its finding: a report on another commit than the one
  the card was filed on creates a new card (changed after the doubt review).
- No new status. The stored event is `dismissed` plus a new optional field `fixRef`
  (omitted on every other status line, so those stay byte-identical). The reason reads
  `fixed by <ref>` (with `: NOTE` when given), so readers unaware of `fixRef` still show it.
- The resolved view carries `fixRef` on every item (null unless closed as fixed; a later
  status event clears it). `fixRef` is accepted only on a `dismissed` event.
- `show` prints the entry's real state instead of `[open]` for closed or deferred ones,
  plus a `fixed by:` line.
- The compliance check that reports "commit closes a card that is still open" names the
  new command in its hint.
- Docs: guide (command list), glossary, requirement catalog.

## Files

- `shared/scripts/lib/triage_resolve.py` (new: writer + CLI handler)
- `shared/scripts/tools/triage_cli.py`, `shared/scripts/tools/triage_promote.py`
- `shared/scripts/triage.py`, `shared/scripts/lib/triage_status_normalize.py`
- `shared/scripts/lib/triage_render.py`
- `shared/schemas/triage_item.schema.json` (declare `fixRef`, only on `dismissed`)
- `shared/scripts/lib/triage_defer.py`, `shared/scripts/github_triage/origin_dedup.py` (a fixed card does not suppress, here and on origin)
- `shared/scripts/lib/doc_inbox.py` (several cards per key: take the newest)
- `plugins/shipwright-compliance/scripts/audit/group_g4.py`

## Rejected alternatives

- A new status `resolved`: every existing reader skips an unknown status, so the card
  would stay open in the Command Center and in older plugin caches.
- A reason code on `dismiss` only: the fixing change would be free text nobody can query.

## Not done on purpose

- No automatic closing on merge.
- No command to reopen a closed card (none exists for `dismiss` either).

## Tests

`shared/tests/test_triage_resolve.py`: round trip through the stored line, refusals,
deferred entry, input validation, later status clears the field, compaction keeps the
event, `show` output.
