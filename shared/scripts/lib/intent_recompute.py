"""The recompute-equality gate of the confirmation recorder (campaign intent-pyramid, U2b-2).

The recorder used to check that the element lines in a question text equal the file, but not the prose around them, the header, the
multi-select flag or the options: a question could ask "tick the ones that are wrong" and be recorded as select = accept. Here the
EXPECTED question is rebuilt by the same builders the agent must use (``intent_question`` / ``intent_question_visible``) from three
inputs only: the on-disk ``intent.md``, the committed German sidecar and the Stand line of the question itself (its six hex
characters must be the file's digest; ``vN`` is a reading aid). The question must then equal it EXACTLY: question text, header,
``multiSelect``, and every option label and description (an option may carry nothing else, so no preview). ``multiSelect`` is
allowed only for non-goals. A mismatch yields a reason that names the first differing field.

Limits, stated: a change question (``Intent diff``) carries text that no file holds, the OLD element and the assistant-written
information lines; those two are read back out of the question and rebuilt, so the surrounding prose, labels and the NEW line are
bound, the OLD text and the notes are information (as the builder already labels them). The German reading lines are bound to the
committed sidecar, never to ``intent.md``. Every German sidecar line shown, and every option label and description, also passes the
same plain-text / hiding checks as the file's own text (no sound rule exists for the MEANING of a German sentence, so a misleading but
plain German line stays information: the verbatim English line is the binding one). Imports only the intent modules, the standard
library and one ``git show`` call.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import subprocess
from pathlib import Path

from lib.intent_markup import element_text_problem, hiding_markup
from lib.intent_parser import ELEMENT_RE, parse_intent
from lib.intent_question import DIFF_HEADER, GROUPS, MULTI_GROUPS, _one_line, group_questions
from lib.intent_question_visible import visible_diff

FIELDS = ("header", "multiSelect", "question_text", "options")
_STAND = re.compile(r"(?m)^Stand v[0-9]+ · ([0-9a-f]{6})$")
_NG = re.compile(r"^NG-[0-9]+\b")
_CHANGED = re.compile(r"^([A-Z]+-[0-9]+) (?:was changed\.|wurde geändert\.)")
_ELEMENT_ID = re.compile(r"\b[A-Z]+-[0-9]+\b")      # any id, whatever char leads it (an en dash, an NBSP and a bracket tail all read as a list line)
_INFO = ("Information, not part of your decision (written by the assistant):",
         "Information, nicht Teil Ihrer Entscheidung (vom Assistenten geschrieben):")


def question_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _diff_candidates(q: dict, doc: dict, stand: str, de: dict | None) -> list[dict]:
    lines = str(q.get("question") or "").split("\n")
    changed = _CHANGED.match(lines[0]) if lines else None
    new = next((e for key in GROUPS.values() for e in doc[key] if changed and e["id"] == changed.group(1)), None)
    if new is None:
        return []
    old, notes = None, []
    for i, line in enumerate(lines):
        if line.startswith(("OLD ", "ALT ")) and not line[4:].startswith("("):
            m = ELEMENT_RE.match("- " + line[4:])
            old = {"id": m.group(1), "name": m.group(2), "text": m.group(3), "status": m.group(4)} if m else None
            if old is None or old["id"] != new["id"]:      # the OLD line must be the same element's
                return []
        if line in _INFO:
            notes = [ln for ln in lines[i + 1:] if ln]
            if any(_ELEMENT_ID.search(n) or element_text_problem(n) for n in notes):      # a note names no element id and is plain text: it must not pass as an element line or hide anything
                return []
    out = []
    for lang in ("de", "en"):
        try:
            out.append(visible_diff(new["id"], old, new, stand, notes, lang, de))
        except ValueError:
            continue
    return out


def _candidates(q: dict, doc: dict, stand: str, de: dict | None) -> list[dict]:
    if q.get("header") == DIFF_HEADER:
        return _diff_candidates(q, doc, stand, de)
    out = []
    for lang in ("de", "en"):
        for group in GROUPS:
            if not doc[GROUPS[group]]:
                continue
            for multi in ((None, False) if group in MULTI_GROUPS else (None,)):
                try:
                    out += group_questions(doc, stand, group, multi, lang, de)
                except ValueError:       # e.g. no German line for an element: that language cannot be rebuilt
                    continue
    return out


def _differs(q: dict, exp: dict) -> list[str]:
    opts = q.get("options")
    got = [(o.get("label"), o.get("description")) for o in opts if isinstance(o, dict)] if isinstance(opts, list) else None
    want = [(o["label"], o["description"]) for o in exp["options"]]
    bare = (isinstance(opts, list) and all(isinstance(o, dict) and set(o) <= {"label", "description"} for o in opts)
            and set(q) <= {"question", "header", "multiSelect", "options"})      # no preview and no other key at either level
    return [f for f, bad in (("header", q.get("header") != exp["header"]), ("multiSelect", q.get("multiSelect") is not exp["multiSelect"]),
                             ("question_text", q.get("question") != exp["question"]), ("options", got != want or not bare)) if bad]


def _sidecar_problem(q: dict, de: dict | None) -> str | None:
    """A German sidecar line that this question shows must be plain text like the file's own (a name or text with markup or an
    invisible character could hide or reword). The sidecar is agent-written, so this is the only check it gets: it bounds the
    characters, not the meaning."""
    lines = str(q.get("question") or "").split("\n")
    for eid, entry in (de or {}).items():
        if not isinstance(entry, dict) or not any(ln.startswith((f"{eid} ", f"{eid}:")) for ln in lines):
            continue      # this sidecar entry is not shown by this question
        for key in ("name", "text"):
            if (why := element_text_problem(_one_line(str(entry.get(key) or "")))) is not None:
                return f"recompute mismatch in question_text: the German sidecar {key} of {eid} is not plain text: {why}"
    return None


def recompute_problem(q: dict, intent_text: str, de_text: str | None) -> str | None:
    """Why ``q`` is not the question the builders make from the file, or ``None`` when it is exactly that question."""
    options = [o.get("label") for o in q.get("options") or [] if isinstance(o, dict)]
    if q.get("multiSelect") and not all(isinstance(lab, str) and _NG.match(lab) for lab in options):
        return "recompute mismatch in multiSelect: a pick-list is allowed only for non-goals (NG ids)"
    for o in q.get("options") or []:
        hidden = [hiding_markup(str(o.get(k) or "")) for k in ("label", "description")] if isinstance(o, dict) else []
        if any(hidden):
            return f"recompute mismatch in options: {next(h for h in hidden if h)}"
    try:
        doc = parse_intent(intent_text)
    except ValueError:
        return "recompute mismatch: intent.md is unparseable, no question can be rebuilt"
    from lib.intent_confirmation import short_digest      # late: intent_confirmation imports this module
    stands = _STAND.findall(str(q.get("question") or ""))
    if len(stands) != 1 or stands[0] != short_digest(doc):
        return "recompute mismatch in question_text: it needs exactly one Stand line holding the file's digest"
    stand = next(ln for ln in str(q["question"]).split("\n") if _STAND.fullmatch(ln))
    de, de_bad = None, False
    if de_text is not None:
        try:
            de = json.loads(de_text)
        except ValueError:
            de = None
        de = de if isinstance(de, dict) else None
        de_bad = de is None
    if (bad := _sidecar_problem(q, de)) is not None:
        return bad
    best: tuple[int, float, list[str]] | None = None
    for exp in _candidates(q, doc, stand, de):
        found = _differs(q, exp)
        if not found:
            return None
        score = (len(found), -difflib.SequenceMatcher(None, str(q.get("question") or ""), exp["question"]).quick_ratio(), found)
        best = min(best, score, key=lambda s: s[:2]) if best else score
    if best is None and q.get("header") == DIFF_HEADER:
        return "recompute mismatch in question_text: a change question must name an element of intent.md, its OLD line must be that element's, and its information lines must be plain text with no element id"
    if best is None:
        return "recompute mismatch in header: no question of that kind can be rebuilt from intent.md and the German sidecar"
    first = min(best[2], key=FIELDS.index)
    return (f"recompute mismatch in {first}: the question differs from the one rebuilt from intent.md, the German sidecar and the Stand line"
            + (" (the German sidecar is unreadable: it must be one JSON object)" if de_bad else ""))


def committed_sidecar(root: Path, rel: str) -> str | None:
    """The German sidecar as COMMITTED at HEAD of the tree ``root`` (``git show``), never the working-tree copy: the agent can edit
    the working tree, and the German line is what the human reads. ``None`` (fail closed: German questions cannot verify) when the
    file is not committed, git fails or the tree is no repository. A commit of a doctored sidecar is visible in history, not
    prevented: the HEAD copy blocks only an uncommitted edit made after the question was built."""
    try:
        done = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True, timeout=15, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        return done.stdout.decode("utf-8") if done.returncode == 0 else None
    except UnicodeDecodeError:
        return None


def neighbour_problem(questions: list, problems: dict[int, str | None], index: int) -> str | None:
    """Why ANOTHER question of the same call spoils this one: a dialog shows all its questions at once, so prose that reframes this
    question ("tick the ones that are wrong") can sit in a neighbour that is no confirmation question or does not recompute."""
    for i, other in enumerate(questions):
        if i == index:
            continue
        if not isinstance(other, dict) or i not in problems:
            return f"question {i + 1} of the same call is not a recomputed confirmation question"
        if problems[i]:
            return f"question {i + 1} of the same call does not recompute"
    return None


def bind(check: dict, bad: str | None) -> dict:
    """``check`` with the reason added, and ``verified`` false, when ``bad`` is a reason."""
    return {**check, "verified": False, "note": "; ".join(filter(None, [check["note"], bad]))} if bad else check
