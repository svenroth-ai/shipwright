# Step B.8 — Semantic Enrichment (Layer 2, inline)

Read `.shipwright/adopt/snapshot.json` and (if present)
`.shipwright/adopt/routes.json`. Read **sample files** for context:

- `README.md` at the project root
- 3–5 top-level route files (sorted by LOC; from `features[].source_file`)
- 2–3 key domain files (from `folder_layers` with name `domain` or `core`)
- Top-5 commit bodies for `git.major_refactor_commits[].sha` via
  `git show --stat <sha>`
- A handful of screenshots from `.shipwright/adopt/screenshots/` if Step
  B.5 produced any

Write a **strict JSON object** to `.shipwright/adopt/enrichment.json`:

```json
{
  "product_description": "2–3 paragraphs explaining the product functionally.",
  "features": [
    {
      "route": "/dashboard",
      "label": "Active-project dashboard",
      "description": "User views current active Shipwright projects...",
      "acceptance_draft": "Given the user is logged in, when they land on /dashboard, then..."
    }
  ],
  "architecture_prose": "Data-flow narrative — Layers -> interactions -> external systems.",
  "architecture_diagram": "```\n  <ASCII box drawing>\n```",
  "conventions_prose": "Human-readable rules distilled from linter configs + code sampling.",
  "adrs": [
    {
      "commit_sha": "abc123",
      "context": "...",
      "decision": "...",
      "consequences": "..."
    }
  ]
}
```

`commit_sha` must be a **real** sha from `git.major_refactor_commits[].sha` —
Step E derives that ADR's title (`subject`) from it via `git log`, and a
hallucinated sha resolves to nothing. `subject` itself is optional here (Step
E derives it); omit it rather than guessing.

**Optional `intent` block** (intent pyramid, U5). Besides the keys above, add what the
code says about the product's intent. Everything in it is written as `assumption`
(what exists, not what is wanted); a person confirms it later in the confirmation
dialogs, never adopt:

```json
"intent": {
  "intent": ["What the product is, for whom and which problem it solves, one sentence each."],
  "non_goals": ["What the code clearly does not try to be."],
  "capabilities": [
    {"name": "Take orders", "text": "What a user can get done, in one sentence.", "routes": ["/orders", "/cart"]}
  ],
  "scenarios": [
    {"text": "A user does A, the system does B, the result is C.", "routes": ["/cart", "/orders"]}
  ]
}
```

- `intent` needs at least one sentence when the block is present; the other lists may be empty.
  Leave the whole block out when the code does not support an honest answer: no block means
  no `intent.md`, never an invented one.
- A capability is something a user would name as a reason to use the product; split one only
  when the user's goal differs, merge two a user would not tell apart. At least one scenario
  per capability. No upper limits, size is information.
- Every `features[].route` belongs to exactly one capability's `routes`. A feature left out has an
  empty `Capability` cell, which Step E counts (`results["intent"]["unassigned_frs"]`), the handoff
  banner reports and audit group P (P1) names.
- Quality-requirement rows (derived from the CI provider and linter configuration) have no route, so no
  capability can name them: they are counted as unassigned too.
- `routes` name features of this same file (the `route` of `features[]`). They fill the
  `Capability` column of the FR table and the `## Scenario paths` table of `spec.md`; the
  texts themselves name no id and no FR.
- Plain one-line sentences in letters, digits, spaces and `. , : ; ( ) ' " - / ! ? %` only:
  no backticks, brackets, links or markup (`intent.md` refuses text that could hide from the
  reader). A capability `name` is short and has no colon.
- An existing `intent.md` is never rewritten (it may hold confirmed elements); the column and
  paths then reuse its ids, matched by capability name and scenario text.
- Step E also writes `.shipwright/adopt/intent-questions.json`: one plain question per element
  not yet confirmed ("is it meant to be like this?"; answers "Yes, intended" / "Is so, should be
  different" / "Don't know, stays an assumption"). Put them to the person with the confirmation
  builder (`shared/scripts/tools/intent_confirm_question.py`); `assumption` is a valid end state.

**Quality leitplanken** (respect these in the inline enrichment):

- **`label` + `description` follow `shared/fr-authoring.md`** — they become the
  Name and Description of an FR, so they are **plain business language**: what
  the function does and what it guarantees, in words a product owner
  understands. No file paths, ADR numbers, HTTP verbs, or code symbols in
  either field — the route belongs in the `route` field and the file in
  `Source`, not in the prose. Read that document before writing enrichment.
  - ❌ `"label": "Pending tool_use list (GET)"`,
    `"description": "Walks unmatched tool_use ids in the JSONL."`
  - ✅ `"label": "Pending questions"`,
    `"description": "Shows every question the assistant is waiting on, so no session sits blocked unnoticed."`
- **Code > Prose**: if README contradicts the actual folder structure, the code
  wins. Derive the function from what the code actually *does* — then state
  that function in business language, not as a description of the code.
- **Don't invent.** If unclear, write `"TBD"` — the Layer-3 review and
  `/shipwright-iterate` will refine.
- **No marketing copy, and no implementation dump either.** Sober and concrete,
  IREB-compatible — but readable by a non-engineer. Never drop a behavioural
  guarantee to sound plainer.
- **ASCII box diagram style**: match the existing convention used in
  `webui/.shipwright/agent_docs/architecture.md` — plain ASCII box-drawing characters
  (`┌`, `─`, `│`, `└`), no Mermaid. Size: roughly 40–60 lines.

**Validation + fallback** (4.4). `generate_adoption_artifacts.py` validates
`enrichment.json` against a strict schema before consuming it. If the file
exists but is malformed (missing required keys, wrong types, missing
`route` on a feature, missing `decision`/`consequences` on an ADR), Step E
fails loud with a clear error — adopt does NOT silently fall back to
"snapshot+routes only" when Layer-2 was attempted.

A second, separate check runs after schema validation, before any artifact
is written: each `adrs[]` entry must resolve to a non-empty `subject` (from
its own `subject` field, or derived from a resolvable `commit_sha`) plus
non-empty `context`/`decision`. A schema-valid entry can still fail this —
e.g. a `commit_sha` that doesn't resolve to a real commit, with no `subject`
given as a fallback — and Step E aborts closed rather than render an
ADR heading over an empty body.

If `enrichment.json` does not exist at all, a deterministic minimal
fallback is generated from the snapshot + routes. Every text field is
clearly labeled as a placeholder ("TBD — Layer-2 enrichment skipped..."),
the file carries `_fallback: true`, and the SKILL.md handoff surfaces a
loud "Layer-2 was skipped" notice. No invented prose, no plausible-sounding
lies.
