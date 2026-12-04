# Path B: CHANGE (modify existing behavior)

> **The interview follows the shared elicitation method** (same as FEATURE).
> Grilling to a shared understanding, one question at a time each with a
> recommended answer, looking facts up in the code instead of asking, glossary
> challenge, edge-case stress-tests, and the **coverage checklist that is not
> finished until every context dimension is answered or recorded `Basis:
> assumed`** are binding and live in `shared/requirement-elicitation.md`. A
> CHANGE elicits *how an existing behaviour should differ* — the same coverage
> guarantee applies to the criteria it adds or edits, so a modified requirement
> is no less completely grilled than a new one.

Same steps as FEATURE (`references/path-a-feature.md`), with these
differences:

- Step 2: see below — same ADD/MODIFY/REMOVE/NONE classification as
  FEATURE; the default for CHANGE is **MODIFY**.
- Step 6: Update existing tests to reflect new expected behavior, then
  implement. Every test you add or edit carries the tag of the FR/AC it
  proves (`references/path-a-feature.md` → "Tag each test"); an edited
  legacy untagged test is tagged now, because F11 `check_test_tag_binding`
  STOPs on it.
- Step 6a: Boundary Probe applies identically — when `touches_io_boundary`
  fires, run the round-trip + 8-probe checklist before commit.
- Step 7.5: Confidence Calibration applies identically — mandatory at
  medium+, also at small with `touches_io_boundary` (see Path A
  Step 7.5).

## Step 2: Spec Update — classify the Spec Impact (always — CHANGE)

1. Identify which spec file(s) cover the affected area.
1a. **MINT-vs-FOLD gate** — identical to FEATURE Step 1a; read
   `shared/fr-authoring.md` (§3). For CHANGE the answer is almost always
   **FOLD**: modifying, completing, or polishing an existing function is
   MODIFY on its FR, never a new row. Minting a row for a change is how a
   requirements table decays into a second changelog.
1b. **Change level (code, always; run it after the build, before the F6 commit)** — `intent_change_report.py level` per [change-level](change-level.md): a CAP/SCN/intent change
   needs the person's confirmation through the builder's `--diff` question; no `intent.md` = "not applicable", nothing fails.
2. **Classify the spec impact** as one or more of ADD / MODIFY / REMOVE,
   or NONE — same four cases as FEATURE Step 2. For CHANGE the default
   is **MODIFY**.
   - **MODIFY** (default for CHANGE) — modifying behavior of an existing
     endpoint, page, or component: update the FR table-row description
     to reflect the new behavior + append new
     `- (E) Given … when … then …` acceptance-criteria lines covering
     the modified behavior + any backwards-compatibility / migration
     guarantees. The FR ID goes to F7 `--affected-frs`. Reference the
     run_id + ADR.
     - Keep the description **plain business language**
       (`shared/fr-authoring.md` §1) — an edit must not smuggle a file path,
       symbol, or ADR number into a row that was previously clean. The
       run_id/ADR provenance belongs in the AC line, not the description.
     - **If this MODIFY widens what the FR must be tested at** (the change
       adds coverage at a layer the row's `Layers` cell does not already
       name), widen the cell by hand now — do not wait for the automated
       path. The automated one (`promote_required_layers.py` at worktree
       setup, B1a step 5.5) only fires on CI-CONFIRMED evidence from an
       already-merged commit, so it can never see THIS iterate's own
       not-yet-run tests; it exists to catch a widening a PRIOR iterate left
       unrecorded, not to substitute for hand-widening the FR you are
       modifying right now.
   - **ADD** (rare for CHANGE) — only when the modification carves out a
     genuinely new user-visible function alongside the old one, and only
     after the gate above says MINT: append a new FR table row + an
     acceptance-criteria block; the new FR ID goes to F7 `--new-frs`.
     Number it deterministically (next free `FR-{split}.NN`, counting live
     **and** removed rows) and name it as a function, per FEATURE Step 2.
     - **The row has seven cells:**
       `| ID | Area | Name | Priority | Description | Basis | Layers |`
       (eight when the table's header carries the optional `Capability`
       column after `Area`: match the header of the table you add to).
       `Basis` is ONE value from `interview` / `code` / `observed` / `tests`
       / `assumed` / `other: <reason>` — anything else, including a blank
       cell, is a hard audit failure. `assumed` also obliges you to **name
       what would settle it** (who to ask, or what to try) as an acceptance
       criterion — never inside the cell, where a qualifier is malformed
       (`shared/fr-authoring.md` §4a).
     - **`Layers` can hard-abort this iterate.** A **bare** cell
       (`unit, e2e`) is a binding declaration: any named layer without an
       executed-passing `@FR`-tagged test becomes a HARD coverage failure
       and finalization exits non-zero, with no bypass. A newly added FR
       always counts as behaviour-changed in the iterate that adds it, so a
       bare cell on an FR whose tests do not exist yet **aborts the run**.
       Write the bare form only if the tests land in THIS iterate; otherwise
       write `unit, e2e (inferred)`, which is advisory and is the honest form
       when the layers have not been verified. See `shared/fr-authoring.md`
       §4a.
   - **REMOVE** — the change deletes a user-visible function: move the
     FR row into a `### Removed Requirements` subsection with the run_id
     and the literal `status: deprecated` (never silently delete).
   - **NONE** — a behavior-preserving internal refactor: record a
     one-line justification and a closed reason code, passed to F7 as
     `--spec-impact none --spec-impact-justification "..."
     --spec-impact-reason-code behavior-preserving` (F5b: same keys).
2a. **Step 2a (Pre-build AC) applies identically** (`references/path-a-feature.md`): per promise the exact AC text
   (`change` with old and new text, or `remove`) or the AC a restore restores. An existing AC that changes or goes
   away always asks; before the build `exempt` is only a claim, F11 tests it against the committed diff.
3. **NONE must be *justified*, not assumed.** The Phase Matrix marks this
   step `always` for CHANGE — that is load-bearing. Scope size is a
   reason the update is *small*, not a reason to skip it. The F11
   verifier (`check_spec_impact_recorded`) FAILS a feature/change
   iterate whose **work up to the recorded commit** touched no `spec.md`
   without a recorded `spec_impact=none` — measured over the merge-base
   range where a trunk base can be corroborated, the single commit otherwise.
4. If `.shipwright/config/shipwright_sync_config.json` exists, update mappings to reflect
   any file moves or renames.
