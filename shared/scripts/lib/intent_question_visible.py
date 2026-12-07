"""Confirmation questions whose whole content is VISIBLE TEXT (campaign intent-pyramid, U2b; companion of ``intent_question``).

The first live dialog showed only the question text: a side panel may not render an option's preview at all. So in this shape
the QUESTION TEXT carries the Stand line and the element lines verbatim (the recorder counts the question text as shown) and no
option carries a preview. ``lang="de"`` adds, above every verbatim ``- `` line, a German line (``CAP-03 Ausliefern: ...``) read
from a sidecar JSON ``{"CAP-03": {"name": ..., "text": ...}}``, never from ``intent.md``. A German line does not start with
``- ``, so the recorder never compares it with the file: it is a reading aid, the verbatim line is the binding (a mistranslation
is therefore information the human acts on, not something code can catch; the record does NOT store the German text that was
shown, so the committed sidecar is the reference text, not proof of what a dialog displayed: doubt review round 1).

The limit counts the question text (:data:`VISIBLE_MAX_CHARS`, measured on 5 December 2026: the terminal panel shows the first 2000 characters); a group over it is split over
further questions, never cut. Same contract otherwise as ``intent_question``: no recommended option, fixed option order, labels
from the fixed registry (``intent_labels``), a reject always offered. Pure and stdlib-only.
"""

from __future__ import annotations

from lib.intent_parser import format_element
from lib.intent_question import (ACCEPT_OPTIONS, DIFF_HEADER, DIFF_OPTIONS, GROUPS, MULTI_GROUPS, _DESCRIPTION_MAX, _HEADERS,
                                 _LABEL_TEXT_MAX, _asks, _one_line, _short, chunk_lines, even_chunks)
from lib.intent_visible_check import VISIBLE_MAX_CHARS       # one definition, shared with the recorder

DE_ACCEPT_OPTIONS = (
    ("Annehmen", "Ja, das stimmt. Es wird als bestätigt festgehalten."),
    ("Ablehnen", "Nein, etwas stimmt nicht. Es bleibt unbestätigt. Mit „Other“ können Sie schreiben, was sich ändern soll."),
)
DE_DIFF_OPTIONS = (
    ("Neue Fassung übernehmen", "Der Text unter NEU gilt. Er wird als bestätigt festgehalten."),
    ("Alte Fassung behalten", "Zurück zum ALTEN Text. Der neue Text ist nicht bestätigt."),
)
_DE_HINT = ("Hinweis: Die Zeilen, die mit „- “ beginnen, sind der englische Originaltext. Nur sie gelten für Ihre Bestätigung. "
            "Die deutsche Zeile darüber ist eine Lesehilfe.")
_EN_HINT = 'Note: the lines that start with "- " are the exact text. Only they count for your confirmation.'


def _de_asks(product: str, pick: bool = True) -> dict[str, str]:
    return {
        "intent": f"Beschreibt das, wofür {product} da ist?",
        "non_goals": (f"Was soll {product} ausdrücklich NICHT sein oder tun? Haken Sie an, was gelten soll. Was Sie nicht anhaken, wird gestrichen."
                      if pick else f"Soll {product} Folgendes ausdrücklich NICHT sein oder tun?"),
        "capabilities": f"Sind das die wichtigsten Dinge, die man mit {product} tun kann?",
        "scenarios": f"Zeigen diese Geschichten, wie {product} wirklich benutzt wird?",
    }


def german_line(el: dict, de: dict | None) -> str:
    entry = (de or {}).get(el["id"])
    if not isinstance(entry, dict) or not str(entry.get("text") or "").strip():
        raise ValueError(f"no German text for {el['id']} (give it in the --de-json file)")
    name = _one_line(entry.get("name") or "")
    text = _one_line(entry["text"])
    if text.startswith("- "):
        raise ValueError(f"the German text of {el['id']} must not start with a dash (it would read as an element line)")
    return f"{el['id']} {name}: {text}" if name else f"{el['id']}: {text}"


def _de_text(el: dict, de: dict | None) -> str:
    return _one_line(((de or {}).get(el["id"]) or {}).get("text") or el["text"])


def visible_group(doc: dict, stand: str, group: str, multi: bool | None, lang: str, de: dict | None) -> list[dict]:
    """The question(s) of one group in the visible-text shape (``lang`` is ``de`` or ``en``)."""
    if lang not in ("de", "en"):
        raise ValueError("lang is de or en")
    if group not in GROUPS or not doc[GROUPS[group]]:
        raise ValueError(f"no {group.replace('_', ' ')} to confirm (one of {', '.join(GROUPS)})")
    if multi and group not in MULTI_GROUPS:
        raise ValueError(f"only {', '.join(MULTI_GROUPS)} can be asked as a pick-list")
    elements = doc[GROUPS[group]]
    german = lang == "de"
    multi = group in MULTI_GROUPS if multi is None else multi
    # The full text of every candidate is in the question itself, so an option description is only a cut-off hint: a long candidate
    # must not silently turn the pick-list into Accept / Reject (it did for NG-02 and NG-04 once they passed 200 characters).
    multi = multi and len(elements) > 1
    blocks = ["\n".join([german_line(el, de), format_element(el)]) if german else format_element(el) for el in elements]
    asks = _de_asks(doc["product"]) if german else _asks(doc["product"])
    hint = _DE_HINT if german else _EN_HINT
    overhead = len(asks[group]) + len(stand) + len(hint) + 40
    chunks = even_chunks(blocks, overhead, VISIBLE_MAX_CHARS) if multi else None
    if chunks is None:
        multi, chunks = False, chunk_lines(blocks, overhead, VISIBLE_MAX_CHARS)
    by_block = dict(zip(blocks, elements))
    asks = _de_asks(doc["product"], multi) if german else _asks(doc["product"], multi)      # the overhead above keeps the longer wording
    questions = []
    for index, chunk in enumerate(chunks, 1):
        part = (f" (Teil {index} von {len(chunks)})" if german else f" (part {index} of {len(chunks)})") if len(chunks) > 1 else ""
        question = {"question": "\n".join([f"{asks[group]}{part}", stand, "", hint, "", *chunk]),
                    "header": _HEADERS[group], "multiSelect": multi}
        if multi:
            question["options"] = [{"label": _short(f"{e['id']} {e.get('name') or (_de_text(e, de) if german else e['text'])}", _LABEL_TEXT_MAX + 8),
                                    "description": _short(_de_text(e, de) if german else e["text"], _DESCRIPTION_MAX)}
                                   for e in (by_block[b] for b in chunk)]
        else:
            question["options"] = [{"label": a, "description": b} for a, b in (DE_ACCEPT_OPTIONS if german else ACCEPT_OPTIONS)]
        questions.append(question)
    return questions


def visible_diff(eid: str, old: dict | None, new: dict, stand: str, notes: list[str], lang: str, de: dict | None) -> dict:
    """One OLD/NEW question of the change flow in the visible-text shape; ``notes`` are the assistant-written information lines."""
    german = lang == "de"
    if old:
        old_line = ("ALT " if german else "OLD ") + format_element(old)[2:]
    else:
        old_line = "ALT (neues Element, es gibt keinen früheren Text)" if german else "OLD (this element is new, there is no earlier text)"
    body = [old_line, "NEU (der Text in der Datei jetzt):" if german else "NEW (the text in the file now):",
            *([german_line(new, de)] if german else []), format_element(new)]
    if notes:
        body += ["", "Information, nicht Teil Ihrer Entscheidung (vom Assistenten geschrieben):" if german
                 else "Information, not part of your decision (written by the assistant):", *notes]
    head = f"{eid} wurde geändert. Welche Fassung soll gelten?" if german else f"{eid} was changed. Which version should stand?"
    return {"question": "\n".join([head, stand, "", _DE_HINT if german else _EN_HINT, "", *body]), "header": DIFF_HEADER,
            "multiSelect": False, "options": [{"label": a, "description": b} for a, b in (DE_DIFF_OPTIONS if german else DIFF_OPTIONS)]}


def shown_length(question: dict) -> int:
    """How many characters one question puts on screen: its largest preview, else the question text."""
    previews = [question.get("preview")] + [o.get("preview") for o in question["options"]]
    return max([len(p) for p in previews if isinstance(p, str)] or [len(question["question"])])


__all__ = ["DE_ACCEPT_OPTIONS", "DE_DIFF_OPTIONS", "VISIBLE_MAX_CHARS", "german_line", "shown_length", "visible_diff", "visible_group"]
