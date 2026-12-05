# Step 1b: Intent first, before any requirement

**Binding.** The product's intent is written down, in the person's words, BEFORE the first requirement (FR) exists. Step 2
(split analysis), Step 3 (manifest) and Step 6 (specs) do not start until `{planning_dir}/intent.md` exists. The reason: the
person can accept what the product does without reading one acceptance criterion, but only if the levels above the
requirements were stated first and the requirements then hang under them. Format: `shared/schemas/intent.schema.json`;
what the file is and who owns it: `shared/glossary.md` (Capability, Key scenario, Element).

**Scope.** Full Application, and a Brief package run (draft from the signed-off brief instead of an interview; the brief's
non-goals become the non-goal candidates). **Extension:** when the project has an `intent.md`, write no new one; every new FR names
one of its capabilities, and a user-visible capability that does not exist yet goes through the change flow of
`/shipwright-iterate` (`change-level.md`), never a rewrite here. An Extension of a project without `intent.md` skips this step.

## 1. Ask in this order (one AskUserQuestion per question, as in Step 1)

This is the order of `shared/requirement-elicitation.md` section 0, applied to the whole product. Everything the person says
here is also part of the interview transcript.

1. **Intent:** what is the product for, for whom, which problem does it solve (1 to 3 sentences, their words).
2. **Non-goals:** what must it explicitly NOT be? Propose 3 or 4 candidates from what you heard; the person keeps the ones that hold.
3. **Capabilities:** what would a user name as a reason to use the product? One short name and one plain sentence each.
   There is no limit on the number. Split one only when the user's goal differs; merge two when a user would not tell them apart.
   Group by what the user gets, never by the component that builds it.
4. **Key scenarios:** at least one per capability, as "the user does A, the system does B, the result is C". Text only, no FR ids.
5. **Then** requirements and criteria (Step 6): each FR serves exactly one capability, and every capability needs a scenario.

## 2. Draft the file (code writes it, you never hand-compose it)

Write a JSON file with the Write tool (scratch, never committed), then let code write `intent.md`:

```json
{"product": "...", "intent": ["..."], "non_goals": ["..."],
 "capabilities": [{"name": "...", "text": "..."}], "scenarios": ["..."]}
```

```bash
uv run "{shared_root}/scripts/tools/intent_write.py" draft --project-root "$(pwd)" --from-json "{scratch_json}"
```

Code assigns the ids in list order (`INT-01`, `NG-01`, `CAP-01`, `SCN-01`) and marks every element `assumption`: you never
set `confirmed`, and the tool refuses to overwrite a file that already holds a confirmed element. A text is one plain
sentence: no FR or AC id, no Markdown (brackets, backticks, links), no line break. Exit 1 prints the rule that was broken: reword and re-run.

## 3. What the later steps owe this file

- **Step 4** asks the person to read it on a page and confirm it (`step-4-confirmation.md`).
- **Step 6** writes the FR table with a `Capability` column (`spec-generation.md`) and a `## Scenario paths` table per spec. Group P
  of the audit (advisory) and `check_intent_first` at Step 8 report an FR with no capability, a capability with no FR and a capability no scenario crosses.
- **`/shipwright-design`** tags each flow with the scenario it realises (`<!-- Scenario: SCN-02 -->`).
