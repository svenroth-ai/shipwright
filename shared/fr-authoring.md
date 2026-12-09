# Writing Functional Requirements

**Binding for every plugin that authors or edits an FR row:**
`/shipwright-adopt`, `/shipwright-project`, `/shipwright-iterate`.

A Functional Requirement says **what the product does for whoever uses it**.
It is read by product owners, auditors, and new joiners — not only by engineers.
Everything about *how* it is built belongs somewhere else (see §6).

---

## 1. Plain language — the primary rule

> **The reader test:** could someone who has never seen the code — a product
> owner, an auditor, a new colleague — read this row and correctly say what the
> product does and what it guarantees?

If the answer is no, the row is wrong, however accurate it is. This is the test
that decides; the fences in §2 and §5 are only the mechanical shortcuts to it.

**Write:**

- the function from the user's or the system's standpoint;
- every behavioural guarantee that matters — what is prevented, what is kept,
  what happens when it goes wrong;
- ordinary words. If a technical term is genuinely unavoidable, add a short
  plain gloss in parentheses: *"idempotent (safe to run twice)"*.

**Never drop a guarantee to sound plainer.** Plain wording, full meaning. If a
plain sentence would lose a real constraint, the sentence is not finished yet —
rewrite it, don't trim it.

### Keep the guarantee, drop the mechanism

| ❌ Implementation prose | ✅ Plain business language |
|---|---|
| `Persisted at ~/.shipwright-webui/settings.json with proper-lockfile-guarded writes.` | Settings are saved safely, so two open tabs can't corrupt each other's changes. |
| `Session state is held client-side; the server is stateless (ADR-034).` | The server keeps no memory of where you were, so several tabs just work. |
| `Renames take effect on the next launch via Claude's --name flag.` | Renaming a task takes effect the next time it starts. |
| `Walks unmatched tool_use ids in the JSONL to derive pending AskUserQuestion blocks.` | Shows every question the assistant is waiting on, so no session sits blocked unnoticed. |

Each ✅ keeps the guarantee (writes are safe, tabs are independent, renames are
deferred, nothing sits blocked) and drops only the mechanism.

---

## 2. Altitude — one function, not a route and not a change

An FR is **one stable, observable function or guarantee** of the product. A *capability* (`intent.md`, CAP-xx) is the level above (to be stored in the FR table's `Capability` column from intent-pyramid U1a, AI-assigned, product-level; unlike `Area`, which is only the rendered split name; optional; the readers take it since U1a, the template does not emit it and no value is filled yet, see section 4a): it groups several FRs and is what a user would name as a reason to use the product. An FR is never a capability. (Tool output, audit titles and `chat-map.json` still use the older word "capability" for an FR-level item until a follow-up renames them.) These are *not* FRs:

| Not an FR | Where it belongs |
|---|---|
| a single HTTP endpoint | `architecture.md` (the interface surface), and its behaviour as acceptance criteria on the FR it serves |
| a bug fix, polish pass, or "Phase 2 of …" | an acceptance-criteria line on the existing FR |
| a refactor with no observable change | the ADR / decision log — Spec Impact `NONE` |
| an ADR or architectural choice | `architecture.md` |

**Altitude test:** can a non-technical person read the *name* as something the
product **can do** or **guarantees**? If the name contains `GET`/`POST`, a
`snake_case` symbol, an ADR number, or the words *completes / modifies /
replaces FR-x*, it is a route or a change — not a requirement.

---

## 3. Mint or fold — decide before writing a row

Before adding an FR row, answer one question:
**is this a product function (what the product does, not a code function) that did not exist before?**

- **FOLD** — the change *completes, polishes, fixes, extends,* or is
  *"Phase N of"* something that already exists.
  → **Do not add a row.** Append acceptance-criteria lines to the existing FR
  and record it as Spec Impact `MODIFY` with that FR in `--affected-frs`.
- **MINT** — a genuinely new, user- or system-observable function.
  → Add one row, per §4 and §5.

Folding is the common case — but only into a requirement the new criterion
**fits** (§3c): fold a criterion only if it serves the same purpose as the
requirement's other criteria; otherwise MINT. A spec that grows one FR per unit of work stops
describing the product and starts duplicating the changelog.

**Worked example.** Four rows had accumulated for one function:

```
❌ FR-01.38 Responsive tablet layout
   FR-01.39 Phone drawer
   FR-01.41 Density polish (modifies FR-01.38/39)
   FR-01.64 iOS zoom fix
```

```
✅ FR-01.38 Works on tablet and phone
     - [ ] … tablet layout …
     - [ ] … phone drawer …
     - [ ] … spacing corrections …
     - [ ] … no unwanted zoom on iOS …
```

One function, four rounds of work recorded as acceptance criteria. The change
history already lives in the commits, the changelog, and `shipwright_events.jsonl` —
it does not need a second home in the requirements table.

---

## 3a. How big is one requirement?

§3 asks *does this deserve a row?* This asks the opposite question about the row
you decided to write: **is it one function, or several wearing one name?**

> **The granularity test:** can you enumerate acceptance criteria that **a
> single delivery** would satisfy? If you cannot, the requirement is too broad
> and gets divided.

Being **unable to enumerate what would settle it** is the signal — it is what
naming several functions at once feels like from the inside. You reach for
criteria, and each one you write turns out to be about a different piece of the
thing; or the list refuses to end; or every criterion is so general that
satisfying it would not tell you the work was done.

This is a different granularity from the one in
`plugins/shipwright-project/skills/project/references/split-heuristics.md`. That
file sizes the **planning unit** — how much work goes into one split so a plan
stays tractable. This sizes **one row in the table**. A split holds many
requirements; getting one right says nothing about the other.

**Signs a requirement names more than one function**

- its description joins two functions with *and*, and only one half has
  criteria (the negative-space pass in `shared/requirement-elicitation.md` §8.1
  finds this reliably);
- its criteria cannot be satisfied by one delivery — some would land in a later
  round, so the row can never honestly be called done;
- it has **no criteria at all**, and attempts to write them keep sliding off.

**The judgement stays human.** No check can decide whether a function is too
broad; that requires reading it. What is observable is the last sign above —
zero criteria — and the compliance audit reports it as **`I6`, advisory** (§7).
Treat an I6 hit as a prompt to apply this test, not as a verdict that the row is
wrong: a requirement can legitimately be waiting for its criteria, and one with
criteria can still be far too broad.

**This rule was written from a failure.** A requirement in Shipwright's own
catalogue carried a single acceptance criterion for an entire delivery phase,
and nobody noticed for months. Nothing was broken, nothing was flagged, and the
row read as finished — which is exactly what an over-broad requirement looks
like until someone tries to build against it.

---

## 3b. The shape of one criterion

§3a asks how big a requirement should be; this asks what one line of it should
look like. An acceptance criterion is a single, testable assertion, written:

```
- (E) Given <the starting situation>, when <what happens>, then <the
  guarantee that must hold>.
```

`shared/glossary.md` and `shared/requirement-elicitation.md` already state this
form when they define *Acceptance Criterion* — this section is what makes it a
rule of `fr-authoring.md` itself, the document Group I actually enforces,
rather than something only quoted about it elsewhere.

**Why the shape matters, not just the presence.** A row can carry text under
"Acceptance Criteria" and still fail the reader test in §1: a status report
about tests that already exist ("Scaffold-creation half — verified…") reads
backwards — it describes what was *checked*, not what the product
*guarantees*, and it cannot be written until after the test exists, inverting
the intended order (criteria first, tests derived from them).

| ❌ Not a criterion (a verification note) | ✅ A criterion |
|---|---|
| "Scaffold-creation half - verified (auth.ts, test_auth.py): confirmed by the existing suite." | "Given a valid request, when a scaffold is created, then the file exists on disk." |
| "Write-denial half - not yet covered." | "Given a denied write, when it is attempted, then it is rejected and nothing is written." |

**Both halves — context and outcome.** `Given` names the starting situation,
`when` names what happens, `then` names the guarantee that must hold
afterward, including what is prevented or rejected. Dropping the `then` clause
leaves an action with no stated guarantee — not yet a criterion.

**One exception: a `(T)` test-pointer line.** A bullet that opens with the marker
`(T)` and carries exactly ONE backticked `path::name` token (for example
``- (T) the reset mail carries a signed link — `tests/test_reset.py::test_mail_link` ``)
points at the test that covers a requirement and has no `Given`/`when`/`then`
shape. When its test moves, rewriting only that token is a correction, not a new
criterion: it passes `I7` when the rest of the line is unchanged and the new token
names a module-level test function (Python) or `it`/`test` title (TS/JS) in a test
file that exists at HEAD, outside pruned directories (`node_modules`, `build`,
`dist`, `.venv`, ...). A token that names no such test is its own finding, and any
other wording change needs `Given`/`when`/`then`. Only the format is excepted:
whether the test really covers the requirement is a separate gate's question. A
file-only pointer without `::name` is not covered and still needs
`Given`/`when`/`then`. Rules and limits: `shared/scripts/lib/fr_test_pointer.py`.

`TBD` remains a legitimate placeholder for a criterion not yet written — this
section governs the shape of a criterion once one is written, not whether one
must exist yet. §7's `I8` is the visibility signal for a `TBD` that has sat
unrefined for a long time; it is advisory and never blocks, since it targets
exactly the legacy content a run did not touch.

---

## 3c. Scope: can this requirement still be split?

One requirement names **one function** with a small, countable set of
promises. The question is never *how many* criteria it has — 20 criteria can be
one function and 8 can be two — but **can it still be split?**

- **Fold or mint:** does the new criterion serve the **same purpose** as the
  requirement's other criteria? Yes → FOLD it. No → MINT a new requirement.
  A criterion that needs a different test setup and a different reader than its
  neighbours is a new function, whatever its topic.
- **The capability test** (the name is kept because the scope-check tool prints it; it asks whether an FR is one function): can each group of criteria be named in **one plain
  sentence without "and"**? If the sentence needs an *and*, the group is two
  functions. (A judgement — a person or the AI makes it.)
- **Stop rule, against hundreds of tiny requirements:** split only if **every
  part has a name a user understands, keeps at least three criteria, AND code
  finds no shared tests or files between the parts.** Parts that share tests or
  files stay one requirement, and a part with fewer than three criteria stays
  folded.
- **Code finds the seams** (`shared/scripts/tools/fr_cluster_report.py`, audit
  `I10`): it groups the criteria of an FR by the tests that name them, the source
  files those tests touch, and the wording they share. Two or more groups
  **of at least three criteria each** that share none of them → splittable, but only
  when at least half of the FR's criteria are named by tests. A criterion that
  sits in a group of fewer than three is **loose**, never a group (a new requirement carved out of one or two
  criteria is too thin to justify a row). One connected group
  (plus loose singles) → stays whole, at any size. Too little evidence (fewer than
  half the criteria named by a test) → the report says **"partial evidence"** or
  **"no evidence"**; it never guesses. The criterion count only sorts the
  worklist, biggest first.
- **Honest limit:** clusters show what is connected in code, not what is one
  function. Two promises that share a test can still be two functions. Code
  proposes; the operator confirms every cut.
- **Performing a cut** (`shared/scripts/tools/fr_split.py`): the AI proposes ONE
  grouping (a small JSON file: the source FR, and per new requirement a plain
  name, a description and the criteria it takes), the operator confirms it, and
  the tool does the rest. It **moves** criteria — never rewords or renumbers one
  (`AC21` stays `AC21`, only the FR part of its id changes) — adds the new
  rows and sections to `spec.md`, re-points the test tags that bind them, and
  records every move in a `## AC-Move-Map` table (old id → new id), so an old
  report, decision note or event that names `FR-01.11/AC21` still resolves. It
  runs a **dry run** first (diff, nothing written). The hard conservation check
  fails the cut — and `--apply` restores every file — unless each criterion
  appears exactly once with its wording unchanged, every test is bound to the
  same criterion under its new id (also in a freshly regenerated traceability
  manifest), no test still names an old id, the new names pass the Group `I1`
  fence, and no single test names criteria of two parts. Each cut is its own PR
  with the list of cuts; the operator approves it.
  The dry run names the new ids (checked against this tree, the AC registry and
  `origin/main`), each new table row (Priority, Basis and Layers are copied from the
  source row unless the grouping sets them) and the test files tagged with the
  bare source FR, so the operator confirms what is copied. The keystone AC gate,
  the pre-build catalog diff, `ac_history` and `fr_history` read the move map: a
  moved criterion is the same criterion, not "removed here, added there". The
  gates accept only rows of the shape `fr_split` writes (same AC number, the
  target in a new FR, a source that is gone); any other row reads as an ordinary
  removal plus addition. Map rows are append-only once merged: never edit or
  delete one, the history views keep using it.
- **At spec time there is no code or test yet,** so `/shipwright-project` blocks
  on the capability test **plus the code form checks** (`step-6-fr-scope.md`): it
  may not finish an FR until each group of its criteria passes the capability
  test and `fr_scope_check.py` exits 0. The gate is skill prose plus that exit
  code (no phase validator runs it). The cluster check runs later, in the audit,
  as advice.

---

## 4. Numbering and grouping

**ID scheme — `FR-{group}.{NN}`.** The group is the planning split; `NN` is the
requirement's number inside it. `FR-04.02` reads as *"second requirement in
split 04"*.

- A new FR takes the **next free `NN` in its split**: the highest number in use
  plus one, counting **both live and removed rows** so a retired number is never
  reused. Never guess a number.
- **IDs are permanent.** They are referenced from tests (`@FR` tags), from the
  append-only `shipwright_events.jsonl`, and from released changelogs. Renaming
  and regrouping are always allowed; renumbering is not.
- If two parallel iterates pick the same number, the duplicate is a **conflict
  to resolve at merge**, not a number to keep. Audit check `I4` flags it.

**Grouping is the split, and `Area` is that grouping's display label — not a
second axis.** `/shipwright-project` already decomposes into splits
(`02-task-board/`, `04-terminal/`), so the group is carried by the ID.

`Area` is **rendered from the ID's group digit**, never stored independently:
`FR-03.xx` belongs to split `03-…` and its `Area` cell is that split's name.
Two grouping axes for one fact diverge; a computed label cannot.

- **Every spec carries the `Area` column**, greenfield and brownfield alike —
  it is part of the one converged table shape (§4a) both generators emit, and
  the column list is not optional.
- **What greenfield still does NOT need is `### Area` sub-sections.** Add those
  only when one split genuinely holds more than one area. A greenfield split
  already carries its grouping in the ID, so in the normal case the sections
  would restate what the IDs already say.
- If you find yourself choosing an `Area` that disagrees with the ID's group,
  **the ID is authoritative** and the requirement is filed in the wrong split —
  create the right split rather than relabelling the cell. (The renderer will
  not follow you: on disagreement it emits `Group NN`, so the inconsistency
  shows up in the table.)

---

## 4a. The row: one shape, and two cells that are graded

Every FR table, greenfield and brownfield, has one shape:

```
| ID | Area | Name | Priority | Description | Basis | Layers |
```

Do not add, drop, rename or reorder a column. Columns are resolved by NAME, so
a renamed column is not a cosmetic choice — it is a column that stopped existing.

One column is optional: `Capability`, placed directly after `Area`
(`| ID | Area | Capability | Name | ... |`). It holds the id of the capability
(CAP-xx) the FR belongs to, assigned by the AI, and may be absent. Every reader
accepts the table with and without it; the template does not emit it and no unit
fills it yet (intent-pyramid U2b). Do not write it by hand into a table that has
no such header.

### `Basis` — how we know this requirement

One value, from a closed set. **A value outside it is a hard audit failure**
(check `I5`), because that is a typo rather than a special case.

| Value | Use when |
|---|---|
| `interview` | a human told us |
| `code` | it was read from source |
| `observed` | it was seen in the running application |
| `tests` | it was derived from existing tests |
| `assumed` | **nobody has confirmed it — and what would settle it is named** |
| `other` | a genuine special case; write `other: <reason>` |

`assumed` is the one that earns its keep. Reach for it whenever you are
tempted to guess: if an interviewee could not recall *why* a limit is 90 and
you wrote down a plausible number, that requirement's basis is `assumed`, not
`interview`. Recording the guess as a guess is the whole point.

**`assumed` is never bare.** It is available only together with **what would
settle it** — who to ask, or what to try. The reason is that the value has two
very different uses that look identical on the page: an honest *we cannot know
this yet*, and a silent *nobody asked*. Naming the settlement separates them,
and it is what turns the guess into scheduled work instead of a permanent one.

**Where the settlement is written: an acceptance criterion, not this cell.**
The `Basis` column takes one bare value from the vocabulary above and nothing
else — `assumed — ask the product owner` is a **malformed** cell that fails
audit `I5`, exactly as `code (auth.ts)` does. So the cell stays `assumed`, and
the requirement carries a criterion naming what would settle it:

```
| FR-01.05 | Auth | Login rate limit | Should | The system SHOULD limit
  repeated failed sign-ins. | assumed | unit |

- [ ] Confirm the threshold with the product owner before build — 5/minute is
      a placeholder nobody has approved.
```

That is the same place `shared/requirement-elicitation.md` §8 already records
every other kind of gap, so there is one home for "what is still open" rather
than two.

**When `assumed` is available at all depends on whether the person who knows is
reachable** — `requirement-elicitation.md` §8 is the binding rule, and it
divides by phase: not for a new project while someone can answer, yes for an
adopted codebase where the decision was made years ago. The ban targets silent
assuming, never honest not-knowing.

Known values take **no qualifier** — write `code`, never `code (auth.ts)`.
`other` never blocks; a bare `other` is only nagged for its missing reason. A
**blank** cell does fail, because declaring the column is opting in and
`assumed` is always available as the honest answer.

**How the cell is normalised before comparison** (one rule, so producer output
and a hand-authored spec cannot diverge): surrounding whitespace is trimmed,
wrapping Markdown emphasis (`` ` ``, `*`, `_`) is stripped, and the result is
lowercased. So `` `Code` ``, `  code  ` and `**CODE**` are all `code`. Nothing
else is normalised — comparison is against the exact ASCII tokens above, so a
Unicode lookalike (a Cyrillic `с` in `сode`) is malformed and **fails loudly**
rather than being silently accepted. That is the intended direction: this column
exists to be checkable.

### `Layers` — which test layers this must be covered at

From `{unit, integration, e2e}`, comma-separated. Two forms, and the difference
is not cosmetic:

| Form | Means | Consequence |
|---|---|---|
| `unit, e2e` (bare) | **you are declaring it.** | **Binding.** A missing layer is a HARD coverage failure that exits non-zero — not a warning. |
| `unit, e2e (inferred)` | **nobody has verified these layers.** Usually a tool wrote it (adopt, a migration), because a tool is usually what produces an unverified guess — but the marker describes the cell's STANDING, not who typed it, and a human may write it honestly. | Advisory. Reported, never blocking. |

**Write the bare form only when the tests exist or you are about to write them
in the same iterate.** Declaring `unit, e2e` on a requirement with no `@FR`-
tagged tests hard-fails finalization on the spot, and there is no bypass — no
env var, no flag, no label. That is intended: a human declaring layers for a
function they are building should be held to it.

**When the layers have not been verified, `(inferred)` is the honest cell** and
it is the one that does not block. `Basis: assumed` expresses the same *kind* of
honesty about a different fact — do not substitute one for the other: `Basis`
records how we know the **requirement**, `Layers` records what it must be
**tested** at. A requirement can be `Basis: interview` and still have entirely
unverified layers. Only the literal parenthesised word counts — `(auto)` and
`(guess)` do **not** match and are read as a binding declaration.

Mind the space: `unit (inferred)` is correct, `unit(inferred)` is not — the
second parses as one unrecognised token and the requirement silently ends up
with no required layers at all.

---

## 5. The name

1. A function phrase, present tense, from the user's or system's standpoint.
2. No `GET`/`POST`/`PUT`/`PATCH`/`DELETE`, no `snake_case` symbols, no file
   paths, no ADR numbers, no iterate slugs. Those go to the acceptance
   criteria or `architecture.md`. **Not** to `Basis` — that column takes one
   value from a closed vocabulary (§4a) and nothing else; the file path a
   requirement came from is exactly what it replaced.
3. About six words. Detail belongs in the description.
4. One FR, one function. A name joining two unrelated functions with
   "and" is usually two FRs.

| ❌ | ✅ |
|---|---|
| `Pending tool_use list (GET)` | Pending questions |
| `Build copy-command for terminal launch (POST)` | Start or resume a task |
| `Embedded terminal — pty + WebSocket bidi + disk-backed scrollback (ADR-067)` | Embedded terminal |
| `Per-run data join (runId → FRs/tests/derived-gates/phase-timings)` | Per-run metrics |

---

## 6. Where the "how" goes instead

Nothing is being thrown away — it is being filed correctly.

| Detail | Home |
|---|---|
| file paths, module and symbol names | `architecture.md`, the code |
| the endpoints serving a function | `architecture.md` — the FR states what the function does, not how it is reached |
| why it was built this way | the ADR / decision log |
| which iterate changed what | commits, changelog, `shipwright_events.jsonl` |
| what must be true for it to be done | the FR's acceptance criteria |

---

## 7. Enforcement

Compliance audit **Group I — Requirement Hygiene** reports drift against this
document.

| Check | Flags | Effect |
|---|---|---|
| `I1` | an FR name carrying a verb, symbol, path, ADR number, or iterate slug | advisory |
| `I2` | an FR description carrying implementation detail | advisory |
| `I3` | an FR that only describes a change to another FR — a fold candidate | advisory |
| `I4` | the same FR ID used twice in one split, or reuse of a retired number | fails the audit |
| `I5` | a `Basis` value outside the §4a vocabulary, or a blank cell in a table that declares the column | fails the audit |
| `I6` | an FR with no acceptance criteria at all (§3a) | advisory |
| `I7` | a criterion that exists but is not in the §3b `Given`/`when`/`then` shape (a `(T)` test-pointer line whose only change is its token is excepted, §3b) | advisory |
| `I8` | a `/shipwright-adopt` `TBD` acceptance-criteria placeholder that has survived 90+ days, read from `git blame` | advisory |
| `I9` | a requirement whose recorded changes never co-occur with a decision-drop / ADR run_id ("Rewritability", REQ3.04c mechanism M7) | advisory, never blocking |
| `I10` | an FR whose criteria fall into two or more groups sharing no test, file or wording — it can still be split (§3c); listed biggest first, with the evidence | advisory, never blocking |

**Advisory** means the finding is reported with its count and IDs but does not
change the audit's verdict or exit code — an existing spec can carry historical
violations and clean up gradually without reddening CI. Fix them when you next
touch the row. `I4` and `I5` are different: two rows claiming one FR ID breaks
the identity that tests and the event log depend on, and a `Basis` value outside
a closed vocabulary is a typo rather than a special case. Both fail for real.

**What THIS iterate adds or edits is held to the letter, not just reported
on.** `/shipwright-iterate`'s finalization gate `check_fr_hygiene_on_touched_rows`
recomputes, from the run's own diff, which FR rows it added or changed (Name,
Description, or acceptance criteria) and enforces `I1`/`I2`/`I7` — a hit
**blocks** finalization. The gate judges the DELTA, not the whole row: a row
can be touched by a Name/Description edit or by a criteria change (the FOLD
pattern §3 recommends) without the other half moving, and only the CELLS that
actually changed and the CRITERIA that are new at HEAD are held to the rules —
a pre-existing violation elsewhere on the same row that this run did not
write is left to the advisory reporting above, exactly like an untouched row.
This is narrower than promoting `I1`/`I2`/`I7` to blocking everywhere: the
advisory reporting above still covers the whole catalogue so a legacy spec can
clean up gradually, while the gate holds only what a run itself chose to write
or edit to the rules it was supposed to follow anyway. See
`references/path-a-feature.md`'s Step 2 for the authoring side of this rule.

`I8` is advisory for a different reason than the touched-row gate above: it
targets exactly the LEGACY content a run did NOT touch (a stale `TBD` left
over from `/shipwright-adopt`), so blocking on it would redden every dormant
adopted repo's compliance dashboard for content nobody in the current run
wrote. It is a dashboard/triage visibility signal, never a gate, and reads its
age from `git blame` on the marker's own line rather than storing new state.

`I5` reports `skip` on a spec with no `Basis` column at all — that is every spec
written before the column existed, and scoring its absent values would make
adopting the column a breaking change. Within the check, `other` is always
advisory: an escape hatch that blocks is not one.

`I1` reports `skip` on a spec shape with no Name column — the §5 fence has
nothing to examine there, and reporting `pass` would be a false green.

`I6` is advisory for a different reason than `I1`–`I3`. It is not a prose
heuristic that legacy specs will trip: whether a row has criteria is objective,
and the check reads the acceptance-criteria shapes both generators actually
emit. It stays advisory because the rule behind it (§3a — too broad gets
divided) is a judgement a person makes; zero criteria is the observable signal
that the judgement is *owed*, not the verdict. A signal that reddened CI would
be read as the verdict.

`I9` is advisory by explicit design decision (REQ3.04c campaign, mechanism
M7 "Rewritability"), not by inference from the reasoning above: an ADR
requirement for every requirement would be bloat, so the check reports
without ever being promoted to a gate. It is also a PROXY rather than a
direct check — no field anywhere links an FR id to a decision drop or ADR
today, so `I9` infers a link transitively, through the run_id shared by a
requirement's recorded change and a decision drop's own record. A run that
changed a requirement without naming it in `--affected-frs`, or that recorded
its rationale in an ADR predating the `**Run-ID:**` convention
(2026-05-16), reads as unlinked even though a rationale may well exist —
named here rather than silently assumed away. See
`shared/scripts/lib/rewritability_links.py` for the full reasoning and the
three-outcome shape (`linked` / `unlinked` / `could_not_determine` — a
requirement with no recorded changes at all is the third, not silently
folded into `unlinked`).

`I10` is advisory because the cut is a judgement: code shows what is connected,
not what is one function, and a legacy catalog must not redden CI. It says
"no evidence" rather than guess when too few criteria are named by tests.

Not linted, deliberately: §5.3 (name length) needs editorial judgement, and a
wrong automated verdict would be worse than silence. §5.4 (one function per FR)
is only *advised* (`I10`) — never decided — by code.
