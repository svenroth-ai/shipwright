"""Recorded human confirmation of ``intent.md`` elements (campaign intent-pyramid, U2a1).

A ``confirmed`` element needs proof that a human answered a dialog showing exactly that text.
The proof is a chained record written by a harness hook (``plugins/shipwright-iterate/scripts/hooks/
intent_confirmation_hook.py``), never by the agent. This module is the pure part both sides share:
what a record is, how a preview is verified against the file, and the F11 rule over the records.

Honest limit: tamper-evident, not tamper-proof. A naive hand-written line is visible (broken chain,
hash mismatch, ``writer`` missing); a scripted forgery through this library is not detectable by F11.
The PreToolUse guard denies the obvious routes. See the constitution rule ``never-intent-self-confirm``.

Contract for the question builder (U2a2, U2b): the QUESTION TEXT carries (a) the element lines VERBATIM as they
stand in ``intent.md`` (``- ID[ name]: text [status]``) and (b) one line starting ``Stand`` that holds
the first six hex characters of :func:`doc_digest`. Lines of any other shape are information. A change-flow question shows the OLD text
in another shape (for example ``OLD - CAP-01 ...``): only the on-disk version may appear as a verbatim line, because every
verbatim line must equal the file. The digest is the LAST word of its ``Stand`` line. Only the question text counts as shown: an option preview may not be rendered, so
an element or digest seen only in a preview never verifies a record (3f-bis).

The one IO function is :func:`append_records` (the German sidecar is read by the hook, not here).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from lib.intent_confirm_lock import acquire as _lock
from lib.intent_confirm_lock import release as _release
from lib.intent_confirm_lock import token_of as _token_of
from lib.intent_labels import LABELS  # noqa: F401  (the fixed label registry, re-exported)
from lib.intent_parser import ELEMENT_RE, parse_intent
from lib.intent_call_check import mark_contradictions, neighbour_problem, response_problem
from lib.intent_recompute import bind, question_sha256, recompute_problem
from lib.intent_visible_check import visible_problem
from lib.shipwright_paths import lock_beside

CONFIRM_DIR_REL = ".shipwright/intent-confirmations.d"
INTENT_REL = ".shipwright/planning/intent.md"
WRITER = "intent_confirmation_hook/2"       # /2 (U2b-2): the record carries question_sha256 and the question was recomputed
OLD_WRITERS = ("intent_confirmation_hook/1",)       # still a chained record, but never read as verified
DE_REL = ".shipwright/planning/intent.de.json"

ACCEPTING = ("accept", "select")

_DIGEST_RE = re.compile(r"(?im)^\s*Stand\b[^\n]*?\b([0-9a-f]{6})\s*$")
_ID_RE = re.compile(r"^([A-Z]+-[0-9]+)\b")
_SAFE = re.compile(r"[A-Za-z0-9._-]{1,128}")
#: Settled ONCE from the payload finding (U2a1, from recorded transcripts, NOT a live hook run; the live check is open and a wrong
#: assumption fails closed): ``tool_input`` carries the question text and its previews. Only the QUESTION TEXT counts as shown (a
#: panel may not render a preview); previews are only checked for contradictions. The weaker digest-only record exists only for a
#: platform whose payload lacks them, and an agent must never be able to pick it per question (it confirms every element of the file).
PREVIEWS_IN_PAYLOAD = True


# ---------------------------------------------------------------------------- hashing
def element_hash(element: dict) -> str:
    """sha256 over id, name and text. A CAP's name is part of what the human confirmed; status is not."""
    body = f"{element['id']}\n{element.get('name') or ''}\n{element['text']}"
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def elements_of(doc: dict) -> list[dict]:
    return [el for key in ("intent", "non_goals", "capabilities", "scenarios") for el in doc[key]]


def doc_digest(doc: dict) -> str:
    """sha256 of the file's content without statuses, so flipping assumption to confirmed keeps it stable."""
    lines = [f"product: {doc['product']}"]
    lines += [f"{e['id']}\t{e.get('name') or ''}\t{e['text']}" for e in elements_of(doc)]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def short_digest(doc: dict) -> str:
    return doc_digest(doc)[:6]


def is_verified(rec: dict) -> bool:
    """A record counts as verified only when the current writer wrote it with the hash of the question it recomputed (U2b-2):
    a record of an older writer, or one without ``question_sha256``, is read as unverified."""
    return (rec.get("verified") is True and rec.get("writer") == WRITER
            and re.fullmatch(r"[0-9a-f]{64}", str(rec.get("question_sha256") or "")) is not None)


def line_hash(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------- preview check
def preview_texts(question: dict) -> list[str]:
    """Every preview string of a question (a question-level one and one per option, as seen in the wild)."""
    out = [question.get("preview")]
    out += [o.get("preview") for o in question.get("options") or [] if isinstance(o, dict)]
    return [t for t in out if isinstance(t, str) and t.strip()]


def verify_preview(texts: list[str], intent_text: str, also_check: tuple[str, ...] | list[str] = (), midline: tuple[str, ...] = ()) -> dict:
    """Compare what the dialog showed with the file on disk. ``verified`` is True only on an exact match.

    ``texts`` are the previews the human was certainly shown. ``also_check`` (question text, labels, descriptions, the
    other options' previews) may not contradict the file but never count as shown. A ``midline`` text (the question text) is shown AND
    may not contradict the file with a line that sits mid-sentence. An unparseable file (a P0) is
    "cannot verify", never clean.
    """
    try:
        doc = parse_intent(intent_text)
    except ValueError as exc:
        return {"verified": False, "note": f"cannot verify: intent.md unparseable ({exc})", "doc_digest": None, "shown": []}
    disk = {e["id"]: e for e in elements_of(doc)}
    digest = doc_digest(doc)
    shown: list[dict] = []
    problems: list[str] = []
    seen_digest = False
    for text in [*texts, *also_check]:
        counted = any(text is t for t in texts)
        for token in (t.lower() for t in _DIGEST_RE.findall(text)):
            seen_digest = seen_digest or counted
            if not digest.startswith(token):
                problems.append(f"digest {token} is not the file's {digest[:6]}")
        for raw in text.splitlines():
            # a shown text holds the line itself; a line mid-sentence is never counted as shown but may not contradict the file
            mid = (not counted) or any(text is t for t in midline)
            for cand in dict.fromkeys([raw.strip(), *(raw[i:].strip() for i in range(len(raw)) if mid and raw.startswith("- ", i))]):
                m = ELEMENT_RE.match(cand)
                if not m:
                    continue
                whole = counted and cand == raw.rstrip()      # only a line at column 0 is certainly a visible list item
                eid, name, body, status = m.groups()
                on_disk = disk.get(eid)
                if on_disk is None:
                    problems.append(f"{eid} is not in the file")
                elif (name or "", body, status) != (on_disk.get("name") or "", on_disk["text"], on_disk["status"]):
                    problems.append(f"{eid} differs from the file")
                if whole:       # listed either way: a mismatching dialog becomes the element's latest (unverified) record
                    shown.append({"id": eid, "sha256": element_hash(on_disk) if on_disk else None,
                                  "draft_sha256": element_hash({"id": eid, "name": name, "text": body})})
    if not seen_digest:
        problems.append("no digest line in the preview")
    if not shown and not problems:
        problems.append("no element text in the preview")
    return {"verified": not problems, "note": "; ".join(problems), "doc_digest": digest, "shown": shown}


# ---------------------------------------------------------------------------- records
def _group(header: str, ids: list[str]) -> str:
    named = re.sub(r"^\s*intent\b[\s:·-]*", "", header, flags=re.I).strip().lower()
    if named:
        return named
    kinds = {i.split("-")[0] for i in ids}
    return {"INT": "intent", "NG": "non_goals", "CAP": "capabilities", "SCN": "scenarios"}.get(next(iter(kinds)), "mixed") if len(kinds) == 1 else "mixed"


def disk_elements(intent_text: str) -> list[dict]:
    try:
        return elements_of(parse_intent(intent_text))
    except ValueError:
        return []


def _ids_of(labels: list[str]) -> set[str]:
    return {m.group(1) for lab in labels for m in [_ID_RE.match(lab)] if m}


def _split_answer(answer: str, labels: list[str], multi: bool) -> tuple[list[str], str]:
    """(chosen option labels, free text). A single select is an exact label or free text."""
    if not multi:
        return ([answer], "") if answer in labels else ([], answer)
    chosen, rest = [], answer
    for lab in sorted(labels, key=len, reverse=True):      # longest first: a label that prefixes another must not match inside it
        quoted = json.dumps(lab, ensure_ascii=False)       # Claude Code sends an item holding ", " or a quote as a JSON string
        item = quoted if (", " in lab or '"' in lab) and quoted in rest else lab      # only that label's own quotes go with it
        if item in rest:
            chosen.append(lab)
            rest = rest.replace(item, "", 1)
    return [lab for lab in labels if lab in chosen], rest.strip(" ,;\n")


def _is_confirmation(q: dict) -> bool:
    """A confirmation question: its header starts with "Intent" or its text or a preview carries the ``Stand`` digest line."""
    return bool(re.match(r"\s*intent\b", str(q.get("header") or ""), re.I)
                or any(_DIGEST_RE.search(t) for t in [*preview_texts(q), str(q.get("question") or "")]))


def build_records(tool_input: dict, tool_response: object, intent_text: str, *, ts: str, session_id: str,
                  tool_use_id: str, dwell_s: float | None, permission_mode: str | None = None, de_text: str | None = None) -> list[dict]:
    """One record per intent-confirmation question of one AskUserQuestion call (chain fields are added on append).

    A question counts as a confirmation question when its header starts with "Intent" or its text or a preview carries the
    ``Stand`` digest line. Only the question text counts as shown (an element or digest seen only in a preview never verifies);
    previews, option descriptions and labels are only checked for contradictions. With no preview at all the record is the weaker
    digest-only fallback.
    """
    answers = tool_response.get("answers") if isinstance(tool_response, dict) else None
    if not isinstance(answers, dict):
        return []
    records: list[dict] = []
    qs = tool_input.get("questions") or []
    asked = [q.get("question") for q in qs if isinstance(q, dict)]
    problems = {i: recompute_problem(q, intent_text, de_text) for i, q in enumerate(qs) if isinstance(q, dict) and _is_confirmation(q)}
    for index, q in enumerate(qs):
        if not isinstance(q, dict) or not isinstance(answers.get(q.get("question")), str) or index not in problems:
            continue
        texts = preview_texts(q)
        header = str(q.get("header") or "")
        options = [o.get("label") for o in q.get("options") or [] if isinstance(o, dict) and isinstance(o.get("label"), str)]
        multi = bool(q.get("multiSelect"))
        chosen, other = _split_answer(answers[q["question"]], options, multi)
        if multi:
            action = "edit" if other else "select"
        elif not chosen:
            action = "edit"
        else:
            action = LABELS.get(chosen[0], "unknown")
        if texts or PREVIEWS_IN_PAYLOAD:
            opts = [o for o in q.get("options") or [] if isinstance(o, dict)]
            qtext = str(q.get("question") or "")
            seen = [qtext] if qtext.strip() else []      # only the question text is certainly rendered: a preview never counts as shown (U2b, 3f-bis)
            rest = list(texts) + [str(o.get("description") or "") for o in opts] + options      # may not contradict the file
            bad_text = visible_problem(qtext)      # the length cap and the hiding check come first: an oversized text is never run through the verifier
            check = verify_preview(seen, intent_text, rest, (qtext,)) if seen and not bad_text else {
                "verified": False, "note": "the question showed no text: nothing is confirmed", "doc_digest": None, "shown": []}
            elements, mode = list({(e["id"], e["draft_sha256"]): e for e in check["shown"]}.values()), "full"
            for bad in (problems[index], neighbour_problem(qs, problems, index), bad_text,      # the question must equal the one rebuilt from the file, and so must its neighbours (U2b-2)
                        "two questions of one call share their text" if asked.count(q.get("question")) > 1 else None,
                        response_problem(tool_input, tool_response)):
                check = bind(check, bad)
        else:
            check = {"verified": False, "note": "no preview in the payload: answer and digest only", "doc_digest": None}
            mode, elements = "digest_only", []
            try:
                doc = parse_intent(intent_text)
                check["doc_digest"] = doc_digest(doc)
                elements = [{"id": e["id"], "sha256": element_hash(e), "draft_sha256": None} for e in elements_of(doc)]
            except ValueError as exc:
                check["note"] = f"cannot verify: intent.md unparseable ({exc})"
        if not multi and (bad := [o for o in options if o not in LABELS] or not any(LABELS.get(o) == "reject" for o in options)):
            why = f"label(s) outside the registry: {', '.join(bad)}" if isinstance(bad, list) and bad else "no reject label offered"
            check = {**check, "verified": False, "note": "; ".join(filter(None, [check["note"], f"question shape: {why}"]))}
        if multi:      # only the candidates the options name; never the rest of the file
            on_disk = {e["id"]: e for e in disk_elements(intent_text)}
            drafts = {e["id"]: e.get("draft_sha256") for e in elements}
            picked = _ids_of(chosen)
            unseen = sorted(_ids_of(options) - {e["id"] for e in elements})
            if unseen:       # an offered candidate (ticked or not) whose text was never shown cannot ride on another element's text
                check = {**check, "verified": False, "note": "; ".join(filter(None, [check["note"], f"{', '.join(unseen)} offered but not shown in the question text"]))}
            elements = [{"id": i, "sha256": element_hash(on_disk[i]) if i in on_disk else None,
                         "draft_sha256": drafts.get(i), "selected": i in picked} for i in sorted(_ids_of(options))]
        records.append({
            "ts": ts, "session_id": session_id, "tool_use_id": tool_use_id, "question_index": index,
            "group": _group(header, [e["id"] for e in elements]), "doc_digest": check["doc_digest"],
            "verified": check["verified"], "verify_note": check["note"], "mode": mode,
            "question_sha256": question_sha256(str(q.get("question") or "")), "answer_label": " | ".join(chosen) or None, "other_text": other or None, "action": action,
            "dwell_s": dwell_s, "permission_mode": permission_mode, "elements": elements, "writer": WRITER,
        })
    return mark_contradictions(records)


def now_ts() -> str:
    t = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int((t % 1) * 1e6):06d}Z"


def dump(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def append_records(root: Path, session_id: str, tool_use_id: str, records: list[dict], slug: str = "") -> int:
    """Append chained records to the session's drop file; a ``tool_use_id`` already in the file writes nothing."""
    if not records or not _SAFE.fullmatch(session_id):
        return 0
    stem = f"{session_id}.{slug}" if _SAFE.fullmatch(slug or "") else session_id   # one file per worktree: parallel branches never share one
    target = root / CONFIRM_DIR_REL / f"{stem}.jsonl"
    lock = lock_beside(root / ".shipwright" / "runtime" / "intent-confirm-locks" / session_id)
    fd = _lock(lock)
    if fd is None:
        return 0           # no lock, no append: a split chain is worse than a missing record (F11 reds that)
    token = _token_of(lock)
    try:
        raw = target.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n") if target.is_file() else ""   # CRLF-safe: the chain hashes LF lines
        if raw and not raw.endswith("\n"):
            return 0       # a torn earlier write: appending would corrupt the chain; fail closed and visible
        lines = [ln for ln in raw.split("\n") if ln]
        if any(f'"tool_use_id":{json.dumps(tool_use_id)}' in ln for ln in lines):
            return 0
        prev = line_hash(lines[-1]) if lines else None
        out = []
        for rec in records:
            rec = {**rec, "prev_record_sha256": prev}
            line = dump(rec)
            out.append(line)
            prev = line_hash(line)
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "ab") as fh:
            fh.write(("\n".join(out) + "\n").encode("utf-8"))
        return len(out)
    finally:
        _release(lock, fd, token)      # unlinks only this holder's own lock file (a taken-over holder never deletes the new one)
