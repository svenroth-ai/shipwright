# Mini-plan U2a2: question builder, read page, capability map

Goal: code, not the agent, builds the intent confirmation question and the page a person reads; every question passes the U2a1 recorder.

1. `format_intent(doc)` / `format_element` beside the U1b parser; re-parses its own output and refuses a document that does not round-trip.
2. `lib/intent_question.py` (pure): group, multi-select (non-goals, 4 per question) and diff payloads; options fixed by code (accept first), no recommendation; greedy chunking under the named constant PREVIEW_MAX_CHARS = 3000 (unmeasured, conservative); at most 4 questions per call.
3. `lib/intent_stand.py`: `Stand vN <hex6>`; N = rank of the file state among the digests in the confirmation drop files, so it does not move when the answer is recorded.
4. `lib/intent_page.py` + `tools/intent_render.py`: read page (id, text, status marker, FR mapping greyed) and `--detail` capability map (one block per CAP, one line per FR title, scenarios from the Scenario paths, test counts from test-traceability.json, no AC text).
5. `tools/intent_confirm_question.py`: CLI, stdout = one dialog's input, `--call N` for further dialogs, `--diff ID --old-file/--old-ref`.
6. Tests: one in-process file (13 cases, ~0.3 s), builder output fed to the recorder's own `build_records`; no subprocess.
Risk: option/preview payload shape and the real preview limit are unverified live (Stop 2).
