"""The writers of ``intent.md`` the project phase uses (campaign intent-pyramid, U4): a draft, and the confirm step.

``build_doc`` turns the agent's plain input (texts only) into an intent document: ids are assigned by code in input
order, every status is ``assumption`` whatever the input says (an agent never sets ``confirmed``), and the text goes through
``format_intent``, the one canonical writer. ``confirm_doc`` is the only place an agent-run flow turns ``assumption`` into
``confirmed``: it flips an element only when the confirmation records the hook wrote already satisfy the F11 rule for that
element (verified, an accept, hash equal to the CURRENT text), and drops a non-goal the person unticked.

Pure functions over text; the command-line tool ``tools/intent_write.py`` does the disk work.
"""

from __future__ import annotations

import copy

from lib.intent_confirmation import element_hash, elements_of, is_verified
from lib.intent_confirmation_rule import _trusted_records, evaluate
from lib.intent_parser import format_intent, parse_intent

_KINDS = (("intent", "INT", "intent"), ("non_goals", "NG", "non_goals"), ("capabilities", "CAP", "capabilities"), ("scenarios", "SCN", "scenarios"))


def _text(item) -> str:
    return (item.get("text") if isinstance(item, dict) else item) if isinstance(item, (str, dict)) else ""


def _kept_ids(items: list, key: str, old: dict | None) -> list[str | None]:      # noqa: C901
    """The id each new item keeps: an old element of the same name (capabilities) or text keeps its id, so a re-draft never renumbers."""
    pool, by_text = {}, {}
    for el in (old or {}).get(key, []):
        pool.setdefault(" ".join((el.get("name") or el["text"] if key == "capabilities" else el["text"]).split()), el["id"])
        by_text.setdefault(" ".join(el["text"].split()), el["id"])
    out: list[str | None] = []
    for item in items:      # pass 1: exact name (capabilities) or exact text; nothing steals an id from a later exact match
        label = item.get("name") if key == "capabilities" and isinstance(item, dict) else _text(item)
        out.append(pool.pop(" ".join(label.split()), None) if isinstance(label, str) else None)
    if key == "capabilities":      # pass 2: a renamed capability with the same sentence keeps its id, if no one claimed it
        for n, item in enumerate(items):
            text = _text(item)
            hit = by_text.get(" ".join(text.split())) if isinstance(text, str) else None
            if out[n] is None and hit is not None and hit not in out:
                out[n] = hit
    return out


def build_doc(spec: dict, old: dict | None = None, reserved: frozenset[str] = frozenset()) -> dict:
    """The document of a draft input ``{"product", "intent": [text], "non_goals": [text], "capabilities": [{"name","text"}], "scenarios": [text]}``."""
    if not isinstance(spec, dict) or not isinstance(spec.get("product"), str) or not spec["product"].strip():
        raise ValueError("the draft needs a non-empty product name")
    doc: dict = {"intent_version": 1, "product": spec["product"].strip()}
    for key, kind, _ in _KINDS:
        items = spec.get(key) or []
        if not isinstance(items, list):
            raise ValueError(f"{key} must be a list")
        out = []
        kept = _kept_ids(items, key, old)
        used = {i for i in kept if i} | {e["id"] for e in (old or {}).get(key, [])} | set(reserved)      # an id once issued (old file, records, spec rows) is never handed to a new element
        free = (n for n in range(1, 10_000) if f"{kind}-{n:02d}" not in used)
        for n, (item, keep) in enumerate(zip(items, kept), 1):
            text = _text(item)
            if not isinstance(text, str) or not text.strip():
                raise ValueError(f"{key} #{n} has no text")
            el = {"id": keep or f"{kind}-{next(free):02d}", "text": " ".join(text.split()), "status": "assumption"}
            if key == "capabilities":
                name = item.get("name") if isinstance(item, dict) else None
                if not isinstance(name, str) or not name.strip():
                    raise ValueError(f"capability #{n} needs a short name")
                el = {"id": el["id"], "name": " ".join(name.split()), "text": el["text"], "status": "assumption"}
            out.append(el)
        doc[key] = out
    for key in ("intent", "capabilities", "scenarios"):
        if not doc[key]:
            raise ValueError(f"the draft needs at least one of: {key}")
    return doc


def draft_text(spec: dict, existing_text: str | None, reserved: frozenset[str] = frozenset()) -> str:
    """The canonical text of the draft; refused while the existing file holds a ``confirmed`` element (its text is the person's)."""
    old = None
    if existing_text is not None:
        try:
            old = parse_intent(existing_text)
        except ValueError:      # fail closed: an unreadable file that still shows a confirmed status is never overwritten
            if existing_text.strip():       # fail closed: any unreadable, non-empty file is the person's to fix or delete
                raise ValueError("intent.md exists but does not parse: fix or delete it first, the draft does not overwrite it")
            old = None
        if old and any(e["status"] == "confirmed" for e in elements_of(old)):
            raise ValueError("intent.md already holds confirmed elements: an agent does not rewrite them (use the change flow)")
    return format_intent(build_doc(spec, old if existing_text is not None else None, reserved if old else frozenset()))


def ready_report(intent_text: str | None) -> dict:
    """What Step 6 needs before it writes the first requirement: a parseable intent with a capability and a scenario to hang FRs under.

    Raises ``ValueError`` (message says what is missing); a resumed session cannot reach the requirement writer around it.
    """
    if intent_text is None:
        raise ValueError("intent.md does not exist: write the intent first (project Step 1b), no requirement before it")
    doc = parse_intent(intent_text)
    for key, what in (("intent", "intent statement (what the product is for)"), ("capabilities", "capability"), ("scenarios", "key scenario")):
        if not doc[key]:
            raise ValueError(f"intent.md declares no {what}: a requirement has nothing to hang under")
    return {"ready": True, "capabilities": [f"{c['id']} {c['name']}" for c in doc["capabilities"]], "scenarios": [s["id"] for s in doc["scenarios"]]}


def _unticked(doc: dict, files: dict[str, str]) -> list[str]:
    """Non-goals the person unticked: the latest record for the id says ``selected: false``, is verified AND is about the CURRENT text.

    A record about older text (the draft was reworded or renumbered since) drops nothing: the element stays and is asked again.
    """
    trusted, _problems = _trusted_records(files)
    trusted.sort(key=lambda t: (str(t[2].get("ts")), t[0], t[1]))
    latest: dict[str, tuple[dict, dict]] = {}
    for _name, _i, rec in trusted:
        for entry in rec.get("elements") or []:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                latest[entry["id"]] = (rec, entry)
    return [e["id"] for e in doc["non_goals"] if e["id"] in latest and latest[e["id"]][1].get("selected") is False
            and latest[e["id"]][0].get("action") == "select" and e["status"] != "confirmed"
            and is_verified(latest[e["id"]][0]) and latest[e["id"]][1].get("sha256") == element_hash(e)]


def confirm_doc(intent_text: str, files: dict[str, str]) -> tuple[str, dict]:
    """(new canonical text, report): unticked non-goals dropped, elements with a satisfied record flipped to ``confirmed``."""
    doc = parse_intent(intent_text)
    report: dict = {"confirmed": [], "dropped": [], "left_assumption": []}
    for eid in _unticked(doc, files):
        doc["non_goals"] = [e for e in doc["non_goals"] if e["id"] != eid]
        report["dropped"].append(eid)
    for el in elements_of(doc):
        if el["status"] == "confirmed":
            continue
        candidate = copy.deepcopy(doc)
        next(e for e in elements_of(candidate) if e["id"] == el["id"])["status"] = "confirmed"
        problems = evaluate(format_intent(candidate), files)
        mine = [p for p in problems if p.split(":", 1)[0] == el["id"]]
        if mine or any(p.split(":", 1)[0] not in {e["id"] for e in elements_of(doc)} for p in problems):
            report["left_assumption"].append(el["id"])
        else:
            el["status"] = "confirmed"
            report["confirmed"].append(el["id"])
    text = format_intent(doc)
    report["unresolved"] = evaluate(text, files)      # what F11 would still red on this file: Step 8 shows it, a later iterate does not trip on it
    return text, report


__all__ = ["build_doc", "confirm_doc", "draft_text", "ready_report"]
