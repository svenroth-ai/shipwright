# B1b: agents decide on waiting doc notes

Complexity: medium. Depends on B1. Added 2026-12-07 on the operator's requirement.

## Why

B1 asks the operator about every waiting note at release. That does not scale
(107 note files added in 30 days). Operator, 2026-12-07: "Das müssen wir genau
gleich machen, wie wir es in der Intent-Kampagne machen, dass das ein Agent
entscheidet und zwar wie beim Review. Internes und externes Review entscheidet,
ob es sinnvollerweise reingefaltet wird. Wenn Sie sich nicht einigen können,
kommt es zu mir." The design below was confirmed with "ja ja".

## Scope

- At release, three voices judge each waiting note: internal reviewer, GPT,
  GLM. Each answers `keep` or `delete`, and may flag "this changes the
  constitution".
- All `keep`: the note becomes a rule line (B1's `rule` path). All `delete`:
  the note is removed. Split: only that note goes to the operator.
- A constitution flag from any voice sends the note to the operator, even when
  all three agree.
- Runs in unattended and campaign releases too. Split notes wait; the release
  never stops or asks there. An attended release shows the operator only the
  notes that need them.
- No external model configured: two independent internal reviewers judge.
- A configured voice that fails or does not answer: the note stays undecided
  and is retried at the next release. Never delete on a missing answer.
- Code over AI: a script builds the request, validates every answer against a
  schema and resolves by unanimity. The rule text written into a doc is the
  note's own text, never text a model wrote. Note text is untrusted input.
- External voices see note texts and the affected rules only, screened for
  secrets and personal data. Use the configured external review routes; add no
  new destination. Reuse the panel code on main
  (`shared/scripts/lib/conversion_panel_*`, agent `panel-voice`) where it fits
  instead of writing a second transport.
- Applies to customer projects. Docs and `docs/hooks-and-pipeline.md` follow.
- Hardening from the B1 review: `doc_bullets.has_control` also refuses Unicode
  tag characters (U+E0000 to U+E007F), which hide text a model reads and a
  person does not see.

## Approved frozen and instruction files

The operator approved on 2026-12-07 (chat, answer "Ja" to a question naming
them): the changelog `SKILL.md`, `references/bullet-folding.md`,
`tests/golden/pinned_prose/references/bullet-folding.md.pin`,
`tests/golden/golden.lock.json` and the matching
`approved_deltas.json` entry. Edit only what this unit needs. Any other frozen
file: stop and report. Golden trace files are not pre-authorised for this unit.

## Done when

Tests cover all keep, all delete, split, constitution flag, missing voice, no
external model, unattended release, and retry without double application; the
release instruction no longer says that notes are folded.

## Not in scope

The WebUI (other repository); changing B1's operator answer command beyond what
showing split notes needs; the `check` category as a panel outcome.
