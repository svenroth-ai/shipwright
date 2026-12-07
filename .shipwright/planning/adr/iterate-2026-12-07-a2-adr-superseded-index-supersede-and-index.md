# A decision can replace earlier ones; the index lists what is in force

Run `iterate-2026-12-07-a2-adr-superseded-index` (campaign `agent-docs`, unit A2). Iterate spec:
`.shipwright/planning/iterate/2026-12-07-a2-adr-superseded-index.md`.

## What is decided

- Both decision writers take `--supersedes ADR-NNN[,ADR-NNN]`. The new entry carries a `Supersedes` line; each target
  gets exactly one `Status: superseded` and a `Superseded-by` line. A missing, malformed, ambiguous or already replaced
  target refuses the whole write. A release keeps and reports such a drop.
- Reading entries is one module (`lib/adr_entries.py`), writing is another (`lib/adr_supersede.py`).
- `decision_log_index.md` lists decisions in force, one `ADR-NNN date title` row without a link.
  `decision_log_index_superseded.md` lists the rest and exists only once there is something to list.

## Internal Plan Review

`opus-plan-reviewer`: two high findings (status spellings, entry boundaries) and smaller ones; accepted ones are fixed,
dispositions in the iterate spec.

## Architecture Review

External: GLM revise, second reviewer revise. Internal `architecture-internal-reviewer`: revise. No reject. All three
proposed to leave replaced entries untouched and derive the relation from the new entry only. Not taken: the campaign
brief fixes the write-back, because an entry is read by grepping its heading and has to say itself that it no longer
holds. The proposal to drop the second index file was not taken for the same reason.

## External Code Review

GLM revise, second reviewer revise. Fixed: a `### Status` sub-heading inside a compact entry; a drop's `supersedes`
must be a JSON array; an empty or non-id `Superseded-by` still retires the entry; an unbolded `Supersedes:` sentence is
prose. Rejected points with reasons are listed in the iterate spec.

## Accepted limits

- An older cached aggregator ignores the `supersedes` key of a newer drop.
- A release with a drop it cannot apply keeps the file and names it in `kept_drops` of the aggregate result; the exit code and status are unchanged, and the changelog skill text (frozen) does not yet mention the field.
- This repository's log is not repaired here (A3), including entries ADR-001 to ADR-008, which sit inside a code block
  and appear in neither index.
