# Mini-plan: b1-inbox-routing

## Inbox
The bullet files in `agent_docs/decision-drops/bullets/` stay the inbox (name grammar unchanged, so the WebUI
pending panel keeps working). Learnings are written through `write_doc_bullet.py` like the other two targets.

## Routing (replaces `doc_bullets.fold`, same call site in `aggregate_decisions.py`)
New module `shared/scripts/lib/doc_inbox.py`, new CLI `tools/route_bullets.py` (`--list`, `--answer`, `--summary`,
`--dry-run`); `fold_bullets.py` stays as a forwarding alias.

- Decisions file: `agent_docs/decision-drops/routing/decisions.json` (a sibling of `bullets/`, so no existing reader
  sees it as a bullet or an ADR drop; the release commit already carries `decision-drops/`).
- Each waiting bullet gets one record: proposal `rule | check | delete | constitution` (deterministic heuristic),
  `answer` empty. Code never writes `answer`.
- A release applies only answered records. `rule`: one line under `## Rules` of conventions.md or architecture.md.
  `check` and `constitution`: the same line marked `(pending check: card X)` / `(pending constitution change: card X)`
  plus one idempotent backlog card; the constitution file itself is never edited by a release. `delete`: remove the
  bullet file only.
- An answer is bound to the bullet text it was given for; a changed bullet is re-proposed.
- Nothing in routing can fail the release: an unreadable decisions file or an unwritable doc keeps the item and
  warns. Dry run writes nothing.
- Disposed runs are remembered in the decisions file only while an ADR drop of that run is still unaggregated.

## No new dated bullets
- `aggregate_decisions` fallback and `write_decision_log._append_architecture_update` write an inbox bullet instead.
- `architecture_doc` treats pending or disposed notes as documented (F11 gate and Group F share it).
- The shape check refuses a dated bullet that is new in `## Architecture Updates`, `## Convention Updates` or
  `## Learnings` of the doc file itself.
- `release_verify.no_decision_drops` counts decision drops only, not the inbox.

## Prose
iterate F2, F3a, reflection, context-loading, F-finalize-bundle; build/deploy/test reflection and phase steps;
hooks-and-pipeline write matrix; guide. Frozen changelog `SKILL.md` and `references/bullet-folding.md` are not
touched (operator words needed); the release shows a notice from code instead.

## Tests first
One item of each kind routed; architecture-impact drop and `write_decision_log` with impact leave architecture.md
unchanged; unattended release leaves items pending and exits 0; second run applies nothing; dry run writes nothing;
corrupt decisions file keeps everything; new dated bullet refused; close-phase check ignores the inbox.
