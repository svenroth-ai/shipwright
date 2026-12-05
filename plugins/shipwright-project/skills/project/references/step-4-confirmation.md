# Step 4: Confirm the intent, then the split structure

**Goal:** the person reads the intent once, on a page, and decides only the text that is theirs (in two short dialogs); the
split structure is approved after. Everything AI-owned (which FR serves which capability, scenario paths, counts) is
shown as information and is never an option to approve.

## Context to read

- `{planning_dir}/intent.md` (written in Step 1b, all elements `assumption`)
- `{planning_dir}/project-manifest.md` - the proposed split structure (read it; do NOT paste its text to the person)

## 1. Read: point at the page, not at text

```bash
uv run "{shared_root}/scripts/tools/intent_render.py" --project-root "$(pwd)" --summary
```

It renders the read page (`.shipwright/runtime/intent-page.md`, generated, never committed) and prints a short summary: one line
per capability and the path of the page. Show that output as it is, ask the person to open the page and read it, and wait.
Do not paste the manifest, the intent or any requirement text into the conversation. The page is rendered from the CURRENT
`intent.md`: run `--summary` again before every dialog that refers to it and after any edit, so the link never shows an earlier draft.

## 2. Decide: two dialogs, built by code

**Dialog 1.** Print the question and pass it to AskUserQuestion UNCHANGED (never reword, reorder or add an option; no option is recommended):

```bash
uv run "{shared_root}/scripts/tools/intent_confirm_question.py" all --project-root "$(pwd)"
```

stderr says `plan HEX; call 1 of N`: when N > 1 print each further dialog with `--call K --plan HEX` and ask it the same way. It
asks one question per group (purpose, non-goals as a pick-list, capabilities, scenarios). A hook (not you) records each answer in
`.shipwright/intent-confirmations.d/`; never write or edit that folder, and commit it together with `intent.md`.

**Dialog 2: contrast questions (2 to 4, plain AskUserQuestion).** Pick real boundary cases from the interview, between two capabilities
or between a capability and a non-goal, and ask where they belong ("Choosing a technology profile: is that Build new or Extend?").
Both options are real, there are no trick questions, and no option is recommended here either.

**Edits.** An answer that changes a text (an "Other" in dialog 1, or an answer in dialog 2) edits the draft JSON of Step 1b and
re-runs `intent_write.py draft`, then asks dialog 1 again for the changed file. The last confirmation is always of the final text:
a record of an older text confirms nothing.

## 3. The split structure

Name the manifest by its path and give one line per split (name and what it holds), then use AskUserQuestion to get the person's
approval. Apply requested changes to `project-manifest.md` directly and re-ask. A change that moves a requirement between
capabilities is AI-owned and needs no intent confirmation; a change to a capability or scenario sentence goes back through Section 2 (nothing is confirmed yet, so `draft` still works).

## 4. Let code set the status (last: Step 8, after the specs are written)

Do NOT run it in this step. Step 6 can still reveal a missing capability or scenario, and `draft` refuses a file that holds a `confirmed`
element. Step 8 (item 8) runs, once the specs exist:

```bash
uv run "{shared_root}/scripts/tools/intent_write.py" confirm --project-root "$(pwd)"
```

It marks an element `confirmed` only when the hook recorded a verified accept of its CURRENT text, and drops a non-goal the person
unticked. Never edit a status by hand. `left_assumption` in its report is a valid end state ("don't know, stays an assumption"). An `unresolved` line (exit 1) is not a valid end state: the file stays untouched, so `draft` still works, and the phase does not complete while `confirm` exits 1. For a line that starts with an element id, re-run `intent_confirm_question.py` for the group holding that id and pass it unchanged (never a hand-built question), then run `confirm` again. STOP and hand it to the operator (naming the record file or element id) when: the same line is still printed after ONE re-ask (whatever kind of answer the person gave); the line is about a record file (chain broken, not written by the hook); `intent_confirm_question.py` itself exits 1; the line is any other shape; or the run is non-interactive. Never loop and never edit the record folder.

**Not interactive:** under Codex (no AskUserQuestion hook) and in a driven single-session run whose `project.manifest-confirm` gate
is `auto-default`, dialogs 1 and 2 are NOT asked and never answered for the person: every element stays `assumption`, and Step 8 says so.

Once an element is `confirmed` the draft is frozen (`draft` refuses) and the project phase has no change flow, which is why it runs last. If an element's text was edited after its dialog (Step 6 gap), ask dialog 1 again for the changed file before Step 8: a record of older text confirms nothing. If `intent_write.py confirm` finds no trusted record at all after dialogs were asked, tell the person their answers could not be recorded (the recording hook comes with `shipwright-iterate` and needs a git repository; without either nothing can be confirmed) rather than showing a plain `left_assumption`.

**On approval of the split structure:** proceed to Step 5 (Create Directories).
