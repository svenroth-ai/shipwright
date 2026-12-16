# Path A: FEATURE (new functionality)

Follow the Phase Matrix in SKILL.md Section 6 to determine which steps run.
Step 7 / Step 7.5 / Step 8 / Step 11a / Step 11b headings are kept inline in
SKILL.md because they are anchors for several drift-protection tests.

> **The interview (SKILL.md Section G) follows the shared elicitation method.**
> Grilling to a shared understanding, one question at a time each with a
> recommended answer, looking facts up in the code instead of asking, challenging
> terms against the glossary, edge-case stress-tests, and the **coverage
> checklist that is not finished until every context dimension is answered or
> recorded `Basis: assumed`** are binding and live in
> `shared/requirement-elicitation.md`. The Goal and Acceptance Criteria written
> in Step 1 are the output of that method; for iterate the surface-specific
> question is the scope of *this* change plus the MINT-vs-FOLD gate (Step 2).
> Write the criteria under `shared/fr-authoring.md`.

## Step 1: Iterate Spec (medium+ only)

Create `.shipwright/planning/iterate/{date}-{short-description}.md` using
this template:

```markdown
# Iterate Spec: {short-description}

- **Run ID:** {run_id}
- **Type:** {feature | change | bug}
- **Complexity:** {level}
- **Status:** draft

## Goal
{1-2 sentences — populated from interview answers (Section G)}

## Acceptance Criteria
- [ ] {AC from interview — concrete, testable}
- [ ] {AC 2}

**Pre-build AC record (Step 2a):** the exact AC text added or changed (old and new for a change), or the AC id a
restore restores; frozen in `ac-record.jsonl`, never asserted as an exemption (computed from the diff).

## Spec Impact
{Classify how this iterate changes the FR spec — see Step 2.}
- **Classification:** {add | modify | remove | none — one or more}
- **ADD** (new FR appended): {FR-XX.YY — short title, or `none`}
- **MODIFY** (existing FR changed): {FR-XX.YY — what changed, or `none`}
- **REMOVE** (FR retired → `## Removed Requirements`): {FR-XX.YY, or `none`}
- **NONE justification:** {required only when Classification is solely
  `none` — why this feature/change touches no FR}

## Out of Scope
- {from interview answer — what explicitly will NOT be done}

## Design Notes
{Filled during Design Check. Include affected mockup files,
 design tokens applied, new vs modified components, deviations
 from visual guidelines with justification}

## Affected Boundaries
{Producer/consumer pairs for any changed serialized format.
 Triggers Boundary Probe sub-step in Build TDD when `touches_io_boundary`
 risk flag fires.

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| {file:fn} | {file:fn} | {env / JSON / YAML / ...} |

If no boundaries touched: write `n/a` with one-line justification.}

## Confidence Calibration
{Mandatory at medium+; mandatory at small when `touches_io_boundary`
 fires. Empirical probes run before F0 Fresh Verification Gate.

- **Boundaries touched:** {list from "Affected Boundaries" above}
- **Empirical probes run:** {one-line per probe + finding — real
  round-trip / edge-case tests, not "I re-read the diff"}
- **Test Completeness Ledger:** {every testable behavior this diff
  introduces/changes — one row each, `tested` (evidence) or `untestable`
  (closed-vocab reason_code). The "could-test-but-didn't" disposition is
  forbidden. Mirror into the F5 `iterate_latest.test_completeness` block;
  the F11 verifier `check_test_completeness_ledger` enforces it.}

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | 1 | {behavior} | tested | {test_name::case PASSED} |
  | 2 | {behavior} | untestable | {requires-prod-credential ·
  requires-external-nondeterministic-service · requires-physical-device ·
  requires-manual-visual-judgment · requires-interactive-tty ·
  covered-by-existing-test} |

- **Confidence-pattern check:** {asymptote (depth): has any "are you
  confident?"-style question already produced "yes" + a subsequent finding
  this run? If yes, run one more probe before F0. AND coverage (breadth):
  every ledger row `tested`/`untestable`, 0 untested-testable?}}

## Verification (medium+)
{Mandatory at medium+. The runner that will produce the F0.5
 surface_verification block.

- **Surface:** web | native | cli | api | none
- **Runner command:** {exact command F0.5 will execute}
- **Evidence path:** {where output lands}
- **Justification (only if surface=none):** {one line — why no startable
  surface exists for this change}}
```

## Step 2: Spec Update — classify the Spec Impact (always)

1. Identify which spec file(s) cover the affected area.
1a. **MINT-vs-FOLD gate — run this BEFORE choosing ADD.** Read
   `shared/fr-authoring.md` (§3). Ask: *is this a product function (what the product does, not a code function) that
   did not exist before?*
   - **FOLD → classify MODIFY, do not add a row.** The change *completes,
     polishes, fixes, extends,* or is *"Phase N of"* something that already
     exists. Append acceptance-criteria lines to the existing FR instead.
     Folding is the common case.
   - **MINT → classify ADD.** Only for a genuinely new, user- or
     system-observable function.
   - **Fold only if it fits (`fr-authoring.md` §3c) — RUN the evidence:**
     `uv run "{shared_root}/scripts/tools/fr_cluster_report.py"
     --project-root "{project_root}" --fr FR-xx.yy --json` for the candidate
     owner FR, and carry its `verdict` and `clusters` (groups, tests, files)
     into the decision. On an error or a non-zero exit, or `{"unparsed": true}`
     ("could not read the catalog"), or `no evidence` / `partial evidence`: code
     cannot say, judge by purpose alone. A NEW AC has no tests yet, so it is
     matched to a group by its purpose and wording only. FOLD when it serves the
     same purpose as the FR's ACs, which is the common case. MINT only when its
     purpose differs from every group AND it needs a different reader AND a
     different test setup; "shares no evidence" alone is never a reason to
     MINT. Size is not the test.
   - A new endpoint, route, or component is **not** by itself a new
     function — it is usually the plumbing of one that already has an FR.
   - Altitude self-check before writing the row: could a non-technical
     person read the FR *name* as something the product can do? If the name
     needs a verb like GET/POST, a `snake_case` symbol, an ADR number, or an
     iterate slug, it is a route or a change — FOLD, don't MINT.
1b. **Change level (code, always; run it after the build, before the F6 commit)** — `intent_change_report.py level` per [change-level](change-level.md): a CAP/SCN/intent change
   needs the person's confirmation through the builder's `--diff` question; no `intent.md` = "not applicable", nothing fails.
2. **Classify the spec impact** as one or more of ADD / MODIFY / REMOVE, or
   NONE. Record it in the iterate spec's `## Spec Impact` section
   (medium+) and carry the same FR IDs into F7 (`--spec-impact`,
   `--affected-frs`, `--new-frs`).
   - **ADD** — a genuinely new user- or system-observable function that
     survived the MINT-vs-FOLD gate: append a new FR table row + an
     acceptance-criteria block. The new FR ID goes to F7 `--new-frs` (and
     `--affected-frs`).
     - **Number it deterministically:** the new FR takes the **next free
       number in its split** — the highest `FR-{split}.NN` in use plus one,
       counting **both live and `### Removed Requirements` rows** so a
       retired number is never reused. Never guess a number. If a parallel
       iterate already took it, resolve the duplicate at merge — never keep
       two rows on one ID.
     - **Name + description follow `shared/fr-authoring.md`:** a function
       phrase (~6 words, no verbs/symbols/paths/ADR numbers), and a plain
       business-language description a product owner can sign off. Put the
       implementation detail in `architecture.md`, not the row.
     - **The row has seven cells:**
       `| ID | Area | Name | Priority | Description | Basis | Layers |`
       (eight when the table's header carries the optional `Capability`
       column after `Area`: match the header of the table you add to).
       `Area` is the split's name (it must match the ID's group digit — if it
       does not, the FR belongs in a different split). `Basis` is ONE value
       from `interview` / `code` / `observed` / `tests` / `assumed` /
       `other: <reason>`; anything else is a hard audit failure, and a blank
       cell fails too — use `assumed` when nobody has confirmed it, and
       **name what would settle it** (who to ask, or what to try) as an
       acceptance criterion on that requirement. The settlement never goes in
       the cell itself: `assumed — ask the PO` is malformed and fails audit
       `I5`. With the operator present, an unanswered-but-answerable question
       is unasked rather than unknowable — see `shared/fr-authoring.md` §4a.
     - **`Layers` — read this before you type it. It can hard-abort this
       iterate.** Two forms, and the choice is binding:
       - `unit, e2e` **(bare) is a declaration.** Compliance treats it as
         authoritative: every named layer with no executed-passing
         `@FR`-tagged test becomes a HARD coverage failure and finalization
         **exits non-zero**. There is no bypass — no env var, no flag, no
         label. A newly added FR is always counted as behaviour-changed in
         the iterate that adds it, so **a bare cell on an FR whose tests do
         not exist yet aborts the run.**
       - `unit, e2e (inferred)` is advisory and never blocks.
       **So: write the bare form only if the tests land in THIS iterate**
       (which is the normal TDD case, and is the preferred one — declare what
       you are about to cover). **If the layers are a guess, write
       `(inferred)`** — the honest cell. Do NOT reach for `Basis: assumed`
       instead: they are different columns answering different questions
       (`Basis` = how we know the requirement, `Layers` = what it must be
       tested at), and a requirement can be `Basis: interview` with entirely
       unverified layers. Mind the space: `unit (inferred)` parses,
       `unit(inferred)` silently yields NO required layers.
       **Manual by construction, not a deferred gap:** a brand-new FR has no
       CI-confirmed test evidence yet, so there is nothing an automated writer
       could promote from — `shared/scripts/tools/promote_required_layers.py`
       (P3.5) only ever *widens* an EXISTING binding from evidence a later CI
       run confirms; it never mints the first cell on a row that did not exist
       when that evidence was produced. Typing this cell by hand on CREATE is
       therefore the whole mechanism for this path, not half of one — the
       automation exists for the widen-an-existing-FR case (see Path B's
       MODIFY section for where that runs).
   - **MODIFY** — an additive side-effect or changed behavior of an
     existing FR, **and every FOLD from the gate above**: update the FR
     table-row description + append new
     `- (E) Given … when … then …` acceptance-criteria lines covering
     the new behavior + any idempotency / no-op guarantees. The FR ID
     goes to F7 `--affected-frs`. Reference the run_id + ADR.
     - Keep the description **plain business language**
       (`shared/fr-authoring.md` §1) — do not let an edit smuggle a file
       path, symbol, or ADR number into a row that was previously clean.
       The run_id/ADR provenance belongs in the AC line, not the description.
   - **REMOVE** — the change deletes a user-visible function: move the
     FR row out of `## 2. Functional Requirements` into a
     `### Removed Requirements` subsection — never silently delete it.
   - **NONE** — a behavior-preserving internal refactor with no
     user-visible change. Record a one-line justification.
3. **NONE is a classification that must be *justified*, not a default.**
   The Phase Matrix marks this step `always` for FEATURE — that is
   load-bearing. The F11 finalization verifier FAILS a feature/change
   iterate whose **work up to the recorded commit** touched no `spec.md`
   unless `spec_impact=none` + a justification was recorded at F7. It reads
   the merge-base range where a trunk base can be corroborated (the single
   commit otherwise), so an integration merge at HEAD normally does not hide
   the spec.md your own commit carried.
4. If `.shipwright/config/shipwright_sync_config.json` exists, add/update mappings for the
   affected files.

> **AC shape (medium+).** ACs MUST be assertion-shaped (mechanically
> verifiable by the F0.5 runner), not story-shaped. Story-shaped ACs
> cannot be empirically driven and silently degrade F0.5 to spec-only
> authorship.

## Step 2a: Pre-build AC — the promise, recorded BEFORE any code (FEATURE, CHANGE and BUG, every complexity)

Step 2 decides which requirement a change belongs to; this step writes down **what it promises**, before the
build, so the promise cannot drift to fit the code. It runs at trivial and small too. **Code decides what code can
decide; the agent only words the promise.** Be exact about what is live and what is only checked later. **Live now:**
the declaration is validated (wording, ids, the ask rule) and an ask stops the unit. **Only a claim now:** before the
build the diff is empty, so an `exempt` item is a **claim**. **F11 is warning-only** and runs after the commit: it
tests the exemption, the wording against the names in the changed code, the frozen text against the catalog,
and for the record it warns when it differs from the base in a removing way and when its commit is not earlier than the first code commit in the PR (in a one-commit iterate order cannot be proven). It never holds the PR.

1. **Declare one item per promise** in a JSON file written with the Write tool (free text never goes through a
   shell command line); the file is `{"items": [item, ...]}`, each item carries `kind` (`add`, `change`, `remove`, `restore`, `unchanged` or `exempt`) and the fields below, spelled exactly as written here; the full shape is in the docstring of `shared/scripts/tools/ac_decision.py`:
   - `add`: `new_text` in `Given ..., when ..., then ...` form (each clause has content), and `owner_fr`, the single FR the MINT-vs-FOLD gate chose. The `ac` id, if given, must be NEW (an id in the base catalog is refused: reword an existing AC with `change`). A new area of the product with no FR yet: `new_fr: {"id": "FR-01.30", "title": "one sentence"}` instead of `owner_fr` (asked once).
   - `change` / `remove`: `ac` and `old_text` copied exactly from the catalog, even if its form is different. For `change`, supply `new_text` in the same `Given ..., when ..., then ...` form as for `add`. `ac_decision.py` rejects a malformed `new_text` before it can be frozen (exit 2).
   - `restore` (a fix): `restores_ac`, the id of the AC the work brings back. **It must exist in the catalog at the
     base** — the tool checks. If no AC names the promise, it is a catalog gap: declare an `add`. A test in the diff should name the AC id.
   - `unchanged` (a behaviour-preserving refactor or dependency bump): `ac`, an existing AC the work leaves true, and
     `files`, which must list ALL observable files of the whole diff (the item says the whole diff changes no behaviour), not only the files this AC concerns. F11 warns when the files differ from the diff, or when no test names the AC - one added in the diff, or one that already exists at the merge-base (a refactor leaves the promise tests untouched; a `restore` still needs a test in the diff).
   - `exempt`: nothing else — a claim that no user- or operator-observable behaviour changes. Observable is
     computed from the diff (`lib/ac_surface.py`, fail-closed: only docs and test roots at the repo or plugin root,
     ledgers, and comment- or blank-line-only hunks do not count). Any text field must be text, not a list or number.
2. **AC text is outcome wording — a hard validation, not a question.** Write it so the operator can read it cold: name every thing by its real name ("the shipwright-iterate skill ...", not "the coordinator"), no role nouns nobody knows ("coordinator", "outside reviewers"), and no phrases like "however the command was typed". This is an instruction, not a code check (a word list would reject valid wording); the operator's "Don't understand" is the backstop. The tool refuses (exit 2, rewrite it) text
   with a file path, a name taken from the changed code, a snake_case/CamelCase/UPPER_SNAKE token, a flag, backticked
   code, or an ADR, AC or FR number. `end-to-end`, `and/or`, `read/write`, product names and a bare slash command pass.
3. **Run it.** The catalog is read at `merge-base(--base-ref, HEAD)` (git), never your working tree:
   `uv run "{shared_root}/scripts/tools/ac_decision.py" --project-root "{project_root}" --from-json "{ac_json}" --base-ref "{base_branch}" --run-id "{run_id}" --bind-id "{campaign_slug}--{unit_id}" --nonce "{campaign_created_at}" --sub-iterate-id "{unit_id}" --out "{decided_json}"` plus `--autonomous` when the run is autonomous
   (add `--autonomous` when this iterate or its campaign runs `--autonomous`: only that flag or the loop environment makes a run unattended, so the default mode becomes `auto` and no question ever stops the run; add `--ac-mode "{ac_mode}"` when the campaign or the user set one; `--base-ref` is required: the branch you were cut from, not `origin/main` by default - when `base_branch` is null (the first stacked sub-iterate) pass the default-branch remote ref, e.g. `origin/main`; if the base cannot be resolved the tool prints `skipped` with a note and exits 0, and F11 still warns later; `--bind-id` is the unit's
   STABLE id, never an attempt id; `--nonce` is the campaign's `created_at` so a recreated campaign cannot reuse an old answer; `--bind-id`, `--nonce` and `--sub-iterate-id` are omitted outside a campaign; the unit id is used only when an unattended run must ask). No spec.md, or any spec with text
   but no FR the tool can read, is **skipped** with a note: nothing is asked, refused or held. **One ask rule:** the operator is asked ONLY when (a)
   an existing AC is changed or removed, (b) no single area of the product owns the new AC, or (c) a new area is proposed.
   Everything else is decided alone, counted (`counts`: auto, asked, exempt, restore, unchanged, answered_inline) and listed in the PR body
   (`references/F11.md`). Exit `0` decided or skipped · `10` ask · `11` explain and ask again (the operator did not understand) · `2` fix the declaration, or the operator said no.
4. **Ask (exit 10), interactively:** print each question to the operator exactly as the tool wrote it. It has a fixed shape: a fixed intro paragraph (what the requirement list is and what to check), then why it is asked (`Finding:`), `Part:` (the spec's own grouping of the requirement, else the top-level directory of the changed paths, else no line - never a name the tool made up), your acceptance-criterion wording UNCHANGED, and `Requirement FR-xx.yy: "<name>"` with the requirement's NAME from the spec (for a new AC the one best-fitting requirement: a small model proposes it, code checks the id exists and fetches the name, and may add one checked `In plain words:` line; with no key or no fit the best match by shared words, else the question shows a drafted `New requirement:` with a `Purpose:` sentence). "No requirement fits, create a new one" asks one more question that shows the drafted requirement (one Yes). A closing `Does this fit?` line leads into the options. The options are numbered and **"Don't understand, need help" is always last**. No model rewording of your wording, no glossary, no area list reaches the operator. Write the reply into the item (`"answer": {"choice": "yes|no|new_fr|explain", "text": "..."}`) and run the tool again. `yes` records it as shown; `new_fr` ("No requirement fits, create a new one") records a new requirement; **`no`** hands the work back: the tool exits `2` telling you to ask the operator in the chat what they want instead, then you change the declaration and run again (a unit in a hands-off run stops there, as with any open question). **`explain` ("Don't understand, need help", exit `11`):** explain the question to the operator in everyday words in the chat, reword the acceptance criterion with the real names of things (rule 2), and run the tool again; the new wording is a NEW question (a stale `explain` settles nothing; a resume of a stored question calls no model). Give the paths you will change in an add item's `files` (the diff is empty before the build) so the `Part:` line can fall back to them.
   **Modes: ask / auto / off.** `--ac-mode` (the campaign's own setting, passed by the orchestrator), else `SHIPWRIGHT_AC_MODE`, else `ac_decision.mode` in `.shipwright/config/shipwright_iterate_config.json`, else `auto` when unattended and `ask` otherwise. **`ask`** is the behaviour above. **`auto`** asks nothing: the tool takes the model's pick (else the best match by shared words, else a new requirement it drafts), records each decision `auto-assigned` and `unconfirmed`, and prints the list "Assignments made without you" (`unconfirmed_assignments` in its JSON and on stderr, changed or removed existing criteria first) - copy it into the PR body and into `result.json` as `ac_unconfirmed` so the campaign end can list it. Wording is still refused (exit 2), and F11 stays a warning. **`off`** prints `skipped`: write no AC record and pass no `--ac-decision` to `write_plan_stub.py`. **Model egress:** with an `OPENROUTER_API_KEY`, one call sends only the AC sentence and each requirement's id and title; `ac_decision.model_suggest: false` or `SHIPWRIGHT_AC_MODEL_SUGGEST=0` stops it (best match by shared words, no network).
   **Unattended runs.** A run is unattended when `SHIPWRIGHT_LOOP_UNIT_ID` is set (non-empty), or
   `--autonomous` is passed; a worktree's folder name proves nothing (guided campaigns use the same per-unit layout and are attended). Under `--autonomous` the default mode is `auto`: changed or removed existing criteria pass through and are listed first in the end list, and `ask`/`off` are explicit opt-ins. In `ask` mode an unattended run is stopped as follows: an inline `answer` is
   REFUSED, and the unit writes the printed `escalation` (`sub_iterate_id`, `bind_id`, and per question the text,
   `question_sha256`, `kind`, `promise` and `options`) to its `result.json`, returns `status:"escalated"`,
   `reason_code:"ac_question_requires_operator"`, and commits and pushes nothing. The orchestrator holds ONLY that unit
   when the hashes recompute from the bind id, item index, kind, promise and options; otherwise it is an ordinary escalation
   (exit 3). The rest of the wave continues; campaign finalize prints the open `ac_questions`. A standalone
   `--autonomous` run records `record_hard_blocker.py --reason-code operator-only-decision` with the fixed detail sentence.
   **The operator answers, not the agent:** `ac_decision.py answer --decided {result.json or decided_json} --item N
   --choice <option number, or yes|no|new_fr|explain> [--text-file wording.txt] --answers {answers_json}`. The answer is
   bound to the sha256 of stable id + nonce + item index + kind + original promise + the canonical options map (not the question's wording, so a moved base never invalidates it) and signed (HMAC under `~/.shipwright/ac_operator.key`,
   made on first use). In an unattended session `answer` refuses unless `SHIPWRIGHT_AC_OPERATOR_CHANNEL` is set (the
   orchestrator shell needs it). **`answered_via` and `unattended` are self-reported; the signature is a guard against
   accident and casual forgery, not authentication — a determined agent with shell access can read the key.** An unsigned
   file answer is recorded `self-reported`, an inline one `inline`; F11 warns on an unattended asked decision not operator-signed; for an attended run the inline answers are only counted (`counts.answered_inline`) - print that as one line in the PR body.
   To resume the held unit: `loop_claim.py mark --state ... --unit ... --status pending --reason ... --operator ...`
   (held -> pending), then run the unit again with `--answers {answers_json}` and the same `--bind-id`.
5. **Freeze:** write the plan stub NOW, before the build (`references/F5b.md` has the JSON file for `goal`, `reason`, `ref`; all three are required for the stub, the tool answers `ref is required` otherwise):

   ```bash
   uv run "{shared_root}/scripts/tools/write_plan_stub.py" --project-root "{project_root}" --from-json "{json_file}" --ac-decision "{decided_json}"
   ```

   Commit the record with the first code. The freeze is an append-only record next to the stub
   (`ac-record.jsonl`); `--force` does not authorize any change to frozen promises, even in `auto` mode. If the writer returns exit 10, save its JSON question and show the operator the old and proposed promises. The operator uses `ac_decision.py answer --decided "{question_json}" --item 0 --choice 1 --answers "{answers_json}"` to approve that exact change. Retry the writer with `--freeze-answers "{answers_json}"`; the original record stays in history.
   **Sentence-form correction only:** write `{"item": 0, "old_text": "exact frozen new_text", "new_text": "Given ..., when ..., then ..."}` using the item's zero-based position. Run `write_plan_stub.py --project-root "{project_root}" --run-id "{run_id}" --repair-ac-shape "{repair_json}"`. The command sends only the two sentences to two isolated, tool-free Claude CLI reviews when the operator has opted in with `SHIPWRIGHT_AC_SHAPE_REVIEW=1`; never enable this on the operator's behalf. Only two positive equivalence verdicts append the correction with the original decision unchanged and needs no operator answer. Then use the corrected text in the catalog. If the review is unavailable, negative or uncertain, take the proposal to the operator. Never rewrite the original record.
   Before F6, `ac_decision.py verify --run-id
   ... --base-ref ...` prints what F11 will warn about (frozen text against the catalog, a catalog AC edited or removed that
   no item names, a restore with no test naming it, wording against the committed diff's names). F11 reads the record from the
   commit and warns if it differs from the base in a removing way or its commit is not earlier than the first code commit. Pass `"ac_decisions"` in the F5b extras. Every record item carries `decided_by` (`operator` | `auto` | `code`) and `confirmed` (true | false), written by the code only (never by the declaration or a model): `operator`/true when a question was asked and answered, `auto`/false when Shipwright assigned it under `auto` (a requirement it created is marked in the record and the end list), `code`/false when the code decided alone by rule and no question was shown (in either mode). With `--run-id` the tool also writes the mode it used to `ac-mode.json` beside the record (commit it): F11 then skips with "Q1 off: mode=off (source=flag|env|config)" when it was `off`.

## Step 3: Mini-Plan (persisted at every tier that runs it)

See `references/iteration-planning.md` for protocol. Save as
`.shipwright/planning/iterate/{date}-{desc}-miniplan.md` at `small` and at
`medium+` alike — only the content depth (work breakdown, alternative
approach) is medium-only, not the file itself.

## Step 3b: User Approval Gate (medium+)

Present the iterate spec + mini-plan summary to the user:

> "Here is my plan:
> - **Scope:** {AC summary from iterate spec}
> - **Approach:** {mini-plan summary}
> - **Out of scope:** {boundaries from iterate spec}
>
> Shall I proceed, or would you like to adjust scope, ACs, or approach?"

**CRITICAL: Wait for user approval before proceeding to build.**

For trivial/small: skip (the confirmation question in Section G is sufficient).

## Step 4: External LLM Review (medium auto, or --review flag)

See `references/iteration-planning.md` for invocation.

## Step 5: Design Check (if UI)

See `references/design-and-testing.md` for 2-tier protocol.

## Step 6 — Build (full body)

The Step 6 / Step 7 / Step 7.5 / Step 8 / Step 9 / Step 10 / Step 11a /
Step 11b / Step 12 / Step 13 / Step 14 headings remain in SKILL.md so the
existing drift-protection tests anchor on them. SKILL.md carries the
governance-rule anchors (Test-Update-Klausel, Registry-driven SSoT,
Silent-skip CI-discipline) inline; this file is reference prose only.

### Tag each test with the requirement it proves

Write the tag together with the test, never afterwards: `@pytest.mark.covers("FR-XX.YY/ACnn")`
on the test function (or once on its `Test*` class), `{ tag: ['@FR-XX.YY'] }` or a preceding
`// @covers FR-XX.YY` on a Playwright/Vitest test (a `describe` tag covers the tests inside it).
Name the AC the test proves; a bare `FR-XX.YY` is allowed when no single AC fits. Write the id
as a string literal: `covers(AC)` with a module constant is a malformed tag (`non_string_arg`),
because the collector reads the source, not the running value. Tags should
point at this iterate's Spec-Impact FRs; a tag outside them WARNs. **Enforced at F11** by
`check_test_tag_binding`, at every complexity: an untagged added test, a stripped tag, an edited
legacy untagged test, or a tag that resolves to no live FR STOPs the run. The two legitimate
exceptions are recorded per test in the F5c `exemptions` block, never per diff:
`fixture-or-helper` (a function pytest does not collect as a test) and `mechanical-refactor`
(the body changed only by renamed identifiers, e.g. a fixture rename across legacy tests).

### Migration apply (if migration files were created during build)

Read `migrations` config from the stack profile (loaded in Step B2).

**Preflight + Apply:**
1. Run `{migrations.preflight_cmd}` — verify environment ready
2. If `safe_nonprod_only` is true, verify target is non-production
3. If preflight fails: Print diagnostic, instruct user to fix. **Stop.**
4. Run `{migrations.apply_cmd}`
5. If apply fails: **Stop immediately.** Do not run tests. Ask user.
6. Verify with `{migrations.list_cmd}`

**Post-migration manual steps:**
7. Check `post_apply_manual_steps` — match `trigger_tag` against changes
8. If matched: inform user, note blocked test areas, wait for confirmation

Apply immediately after creating the migration, before running tests.

### Test commands

```bash
npx vitest run
npx tsc --noEmit

# Integration tests (if CRUD/DB changes)
npx vitest run --config vitest.integration.config.ts

# pgTAP tests (if new RLS migrations)
supabase test db
```

## Step 13: Escalation Check

See `references/mid-flight-escalation.md`.

## Step 14: Finalize

Go to Finalization (F0 .. F12) in SKILL.md.
