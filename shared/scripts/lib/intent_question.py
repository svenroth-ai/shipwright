"""AskUserQuestion payloads for confirming ``intent.md`` elements (campaign intent-pyramid, U2a2, brief section 4).

Code builds the question; the agent passes it through. Three shapes, all satisfying the U2a1 recorder's contract
(``lib.intent_confirmation``: element lines VERBATIM as in the file, one ``Stand`` digest line, labels from the
fixed registry, a reject offered):

* **group**: one single-select question per group (or per chunk of it), options Accept / Reject.
* **multi-select**: non-goals are picked, not approved; one question per up to four candidates.
* **diff**: one question per changed element, the NEW verbatim line plus the OLD text in another shape, options
  "Take the new version" / "Keep the old one"; what it newly includes or excludes and which FRs it moves are
  assistant-written information lines, never options.

There is NO recommended option anywhere and the option order is fixed by code (accept first). Free text goes
through the dialog's "Other"; the recorder stores it as an edit that confirms nothing (a single-select has no
question-level preview, so it is unverified).

**Chunking.** A preview carries its whole group and must stay under :data:`PREVIEW_MAX_CHARS`; a group that does
not fit is split over further questions, never truncated (a truncated line would not be verbatim). A dialog holds
at most :data:`MAX_QUESTIONS_PER_CALL` questions, so :func:`split_calls` spreads the questions over calls.

**Visible text (U2b).** ``lang="de"|"en"`` builds the shape without previews, the element lines in the question text itself
(``lib/intent_question_visible.py``): a panel need not render a preview. The default (``lang=None``) is the preview shape above.

**``vN`` in the Stand line is a reading aid; the six hex characters are the binding** (the recorder checks only those).

**The limit is a named conservative constant, not a measurement.** U2a1 did not live-measure what a preview may
hold; 3000 characters is far below any size a side panel is known to show and still fits seven capability
sentences of about 300 characters each in one question (the shipwright case). Change the one constant when a live
dialog shows the real limit.

Pure and stdlib-only.
"""

from __future__ import annotations

from lib.intent_parser import format_element

#: Conservative, unmeasured limit for one preview, in characters (see the module docstring).
PREVIEW_MAX_CHARS = 3000
MAX_QUESTIONS_PER_CALL = 4
MAX_MULTI_OPTIONS = 4
_LABEL_TEXT_MAX = 50
_DESCRIPTION_MAX = 200

#: Group name (the CLI word) -> key in the parsed document, in dialog order.
GROUPS: dict[str, str] = {"intent": "intent", "non_goals": "non_goals", "capabilities": "capabilities", "scenarios": "scenarios"}
MULTI_GROUPS = ("non_goals",)

#: "Intent" first: the recorder treats a header starting with it as a confirmation question. Headers stay <= 12 chars.
_HEADERS = {"intent": "Intent", "non_goals": "Intent: NGs", "capabilities": "Intent: CAPs", "scenarios": "Intent: SCNs"}
_TITLES = {"intent": "Purpose", "non_goals": "Non-goals", "capabilities": "Capabilities", "scenarios": "Key scenarios"}
DIFF_HEADER = "Intent diff"
#: The only information lines a change question may carry (the recorder reads them from here: a line that starts otherwise is refused).
NOTE_LABELS = (("included", "Newly included"), ("excluded", "Newly excluded"), ("moves", "FRs this moves"))
OLD_NOTE_FILE = "OLD from a file supplied by the assistant, not from git history"


def open_only(doc: dict) -> dict:
    """The document with only its ``assumption`` elements: what is still open. The Stand line stays the digest of the WHOLE file
    (the caller computes it from ``doc``); the recorder rebuilds this same view, so a question that shows only the open elements is
    bound exactly like a full group (``intent_recompute._candidates``)."""
    return {**doc, **{key: [e for e in doc[key] if e["status"] == "assumption"] for key in GROUPS.values()}}


def info_notes(extra: dict) -> list[str]:
    """The information lines of one change question, in builder order: one ``Label: value`` line per label that has a value."""
    return [f"{label}: {_one_line(extra[key])}" for key, label in NOTE_LABELS if extra.get(key)]

ACCEPT_OPTIONS = (
    ("Accept", "Yes, this is right. It is recorded as confirmed."),
    ("Reject", "No, something is wrong. It stays unconfirmed. Use Other to type what should change."),
)
DIFF_OPTIONS = (
    ("Take the new version", "Use the text shown under NEW. It is recorded as confirmed."),
    ("Keep the old one", "Go back to the OLD text. The new text is not confirmed."),
)


def _asks(product: str, pick: bool = True) -> dict[str, str]:
    """``pick`` False: the non-goals are asked as Accept / Reject, so nothing may speak of ticking."""
    return {
        "intent": f"Does this describe what {product} is for?",
        "non_goals": (f"Which of these should {product} deliberately NOT do or be? Tick the ones that hold; an unticked one is dropped."
                      if pick else f"Should {product} deliberately NOT do or be the following?"),
        "capabilities": f"Are these the main things a person can do with {product}?",
        "scenarios": f"Do these stories show how {product} is really used?",
    }


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _one_line(text: str) -> str:
    return " ".join(str(text).split())


def chunk_lines(lines: list[str], overhead: int, limit: int = PREVIEW_MAX_CHARS, max_items: int | None = None) -> list[list[str]]:
    """Greedy split in order. A line that alone exceeds the room still gets its own chunk: never dropped, never cut."""
    chunks: list[list[str]] = [[]]
    size = overhead
    for line in lines:
        room_gone = size + len(line) + 1 > limit
        full = max_items is not None and len(chunks[-1]) >= max_items
        if chunks[-1] and (room_gone or full):
            chunks.append([])
            size = overhead
        chunks[-1].append(line)
        size += len(line) + 1
    return chunks


def even_chunks(lines: list[str], overhead: int, limit: int = PREVIEW_MAX_CHARS) -> list[list[str]] | None:
    """Pick-list chunks of 2-4 candidates each (a multi-select needs at least two options): the fewest, evenest split that fits; ``None`` when none does."""
    n = len(lines)
    most = max(n // 2, 1)
    for k in range(-(-n // MAX_MULTI_OPTIONS), most + 1):
        base, extra = divmod(n, k)
        chunks, at = [], 0
        for i in range(k):
            size = base + (1 if i < extra else 0)
            chunks.append(lines[at:at + size])
            at += size
        if all(overhead + sum(len(ln) + 1 for ln in c) <= limit for c in chunks):
            return chunks
    return None


def _preview(title: str, stand: str, body: list[str]) -> str:
    return "\n".join([title, stand, "", *body])


def _options(pairs: tuple[tuple[str, str], ...], preview: str | None) -> list[dict]:
    return [{"label": label, "description": desc, **({"preview": preview} if preview else {})} for label, desc in pairs]


def group_questions(doc: dict, stand: str, group: str, multi: bool | None = None, lang: str | None = None,
                    de: dict | None = None) -> list[dict]:
    """The question(s) for one group, chunked to the preview limit. ``multi`` defaults to True for non-goals.

    ``lang`` ``"de"`` / ``"en"`` builds the visible-text shape instead (``intent_question_visible``; ``de`` is the German sidecar)."""
    if lang is not None:
        from lib.intent_question_visible import visible_group
        return visible_group(doc, stand, group, multi, lang, de)
    if group not in GROUPS:
        raise ValueError(f"unknown group {group!r} (one of {', '.join(GROUPS)})")
    elements = doc[GROUPS[group]]
    if not elements:
        raise ValueError(f"the file has no {_TITLES[group].lower()} to confirm")
    if multi and group not in MULTI_GROUPS:
        # the F11 rule reds an unticked candidate that stays in the file, i.e. forces its removal: only non-goals are picked
        raise ValueError(f"only {', '.join(MULTI_GROUPS)} can be asked as a pick-list")
    multi = group in MULTI_GROUPS if multi is None else multi
    # A pick-list needs two options, and every candidate must be readable in full in its own description (the label is cut);
    # anything else is asked as Accept / Reject.
    multi = multi and len(elements) > 1 and all(len(el["text"]) <= _DESCRIPTION_MAX for el in elements)
    lines = [format_element(el) for el in elements]
    overhead = len(f"{_TITLES[group]} (part 99 of 99)") + len(stand) + 3
    chunks = even_chunks(lines, overhead) if multi else None
    if chunks is None:                         # no pick-list split fits the preview limit
        multi, chunks = False, chunk_lines(lines, overhead)
    by_line = dict(zip(lines, elements))
    asks = _asks(doc["product"], multi)
    questions = []
    for index, chunk in enumerate(chunks, 1):
        part = f" (part {index} of {len(chunks)})" if len(chunks) > 1 else ""
        preview = _preview(f"{_TITLES[group]}{part}", stand, chunk)
        question = {
            "question": f"{asks[group]}{part}\n{stand}",
            "header": _HEADERS[group],
            "multiSelect": multi,
        }
        if multi:     # a multi-select option cannot carry a preview: the question-level one is what the recorder reads
            question["options"] = [{"label": _short(f"{e['id']} {e.get('name') or e['text']}", _LABEL_TEXT_MAX + 8),
                                    "description": _short(e["text"], _DESCRIPTION_MAX)} for e in (by_line[ln] for ln in chunk)]
            question["preview"] = preview
        else:
            question["options"] = _options(ACCEPT_OPTIONS, preview)
        questions.append(question)
    return questions


def diff_questions(old_doc: dict | None, doc: dict, stand: str, ids: list[str], info: dict[str, dict] | None = None,
                   old_note: str | None = None, lang: str | None = None, de: dict | None = None) -> list[dict]:
    """One OLD/NEW question per changed element id. ``info[id]`` may carry ``included``, ``excluded`` and ``moves``;
    ``old_note`` names where the OLD text came from when it is not git history (shown as an information line)."""
    on_disk = {e["id"]: e for key in GROUPS.values() for e in doc[key]}
    before = {e["id"]: e for key in GROUPS.values() for e in (old_doc[key] if old_doc else [])}
    questions = []
    for eid in dict.fromkeys(ids):             # a repeated id would make two questions with the same text
        if eid not in on_disk:
            raise ValueError(f"{eid} is not in the file: a removed element has nothing to confirm")
        old, extra = before.get(eid), (info or {}).get(eid) or {}
        if old and format_element({**old, "status": ""}) == format_element({**on_disk[eid], "status": ""}):
            raise ValueError(f"{eid} has the same text as before: there is no change to confirm")
        if lang is not None:       # the visible-text shape: everything in the question text, no preview
            from lib.intent_question_visible import visible_diff
            notes = info_notes(extra)
            questions.append(visible_diff(eid, old, on_disk[eid], stand, notes + ([old_note] if old_note else []), lang, de))
            continue
        old_line = ("OLD " + format_element(old)[2:]) if old else "OLD (this element is new, there is no earlier text)"
        body = [old_line, "NEW (the text in the file now):", format_element(on_disk[eid])]
        notes = info_notes(extra)
        notes += [old_note] if old_note else []
        if notes:
            body += ["", "Information, not part of your decision (written by the assistant):", *notes]
        questions.append({
            "question": f"{eid} was changed. Which version should stand?\n{stand}",
            "header": DIFF_HEADER,
            "multiSelect": False,
            "options": _options(DIFF_OPTIONS, _preview(f"Change to {eid}", stand, body)),
        })
    return questions


OVERSIZE_NOTE = "OVERSIZE: may be cut on screen, read the page"


def _note_after_stand(preview: str) -> str:
    """The preview with the note right after its Stand line, so a panel that cuts the end still shows it."""
    title, stand, rest = (preview.split("\n", 2) + ["", ""])[:3]
    return "\n".join([title, stand, OVERSIZE_NOTE, rest])


def mark_oversize(question: dict) -> dict:
    """A copy of a question marked as possibly cut on screen, for the human: the note sits in the question text and right after
    the Stand line of every preview, and the header's last character becomes ``!`` (``Intent: CAPs`` becomes ``Intent: CAP!``,
    still within 12 characters). The record does NOT carry the OVERSIZE fact: the recorder never verifies an over-limit question
    text (``visible_problem``), and the changed header does not match any rebuilt question, so the record is unverified and says
    why. The ``group`` of such a record is the changed header, which is incidental and nothing reads it as a mark."""
    marked = {**question, "header": question["header"][:11] + "!",
              "question": f"{question['question']}\n{OVERSIZE_NOTE}"}
    if isinstance(question.get("preview"), str):
        marked["preview"] = _note_after_stand(question["preview"])
    marked["options"] = [{**o, "preview": _note_after_stand(o["preview"])} if isinstance(o.get("preview"), str) else dict(o)
                         for o in question["options"]]
    return marked


def split_calls(questions: list[dict], alone=lambda q: False) -> list[dict]:
    """Spread questions over dialogs of at most four; each call is exactly one AskUserQuestion input. A question for which ``alone(q)``
    holds (a change question with information lines: the recorder unverifies its neighbours) gets a call of its own."""
    calls: list[list[dict]] = []
    batch: list[dict] = []
    for q in questions:
        if alone(q):
            calls += [batch] if batch else []
            calls.append([q])
            batch = []
            continue
        batch.append(q)
        if len(batch) == MAX_QUESTIONS_PER_CALL:
            calls.append(batch)
            batch = []
    calls += [batch] if batch else []
    return [{"questions": c} for c in calls]


__all__ = ["DIFF_HEADER", "GROUPS", "MAX_MULTI_OPTIONS", "MAX_QUESTIONS_PER_CALL", "PREVIEW_MAX_CHARS",
           "OVERSIZE_NOTE", "chunk_lines", "diff_questions", "group_questions", "mark_oversize", "open_only", "split_calls"]
