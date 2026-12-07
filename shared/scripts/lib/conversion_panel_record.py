"""The panel record: what each voice said about each candidate test, append-only and sealed (campaign dfp-binding, unit G12).

One JSON file in T0's folder (``panel.json``, tracked, so it reaches ``Tq``'s pull request and the gate-1 document). The record holds, per candidate, its
``T-nn`` id (assigned inside ``Tq``), the dossier hash and the eligibility verdict, and one entry per voice and test: route, model id, time, the dossier hash
it answered, and the **verdict block** (``disposition``, ``reason``, ``needs_promise``) or the cause that no verdict exists. The hash of a raw provider
reply stays in the campaign directory, not here. ``add_answer`` only appends and refuses: a sealed record (a late answer), a test or voice that is not
in the record, an answer to another dossier hash, a second answer of one voice for one test (a voice is asked once; asking again until it agrees would
turn a split into a vote of persistence), and a verdict that is not exactly the schema. ``record_hash`` joins the gate-1 check code, so an edit after
``Tq`` merged fails ``decisions validate``. Stated limit: providers do not sign replies and the internal voice cannot be proven, so a writer who can
edit tracked files could forge a record; the controls are the review of ``Tq``'s pull request, the two external voices that must agree and the
eligibility re-run on the merge tree. Pure functions.
"""

from __future__ import annotations

import hashlib
import json

from lib.conversion_panel_dossier import DISPOSITIONS

__all__ = ["CAUSES", "PANEL_FILE", "PanelRefused", "VOICES", "add_answer", "new_record", "record_hash", "seal", "verify"]

PANEL_FILE = "panel.json"
VERSION = 1
VOICES = ("internal", "gpt", "glm")
#: why a voice has no verdict (the ``later`` rows are broken down by these in the gate-1 document)
CAUSES = ("missing", "late", "refused", "off_schema", "over_budget", "authorization_off", "screen", "error", "tool_use")
_ENTRY_KEYS = {"voice", "test", "route", "model", "at", "dossier", "verdict", "cause"}
_VERDICT_KEYS = {"disposition", "reason", "needs_promise"}


class PanelRefused(Exception):
    """An answer the record does not take (nothing was written)."""


def new_record(plugin: str, tree_commit: str | None, candidates: dict[str, dict], at: str) -> dict:
    """An empty record. ``candidates`` is ``{test id: {"dossier", "source_digest", "eligible", "eligibility"}}``; ``T-nn`` ids follow the sorted test ids."""
    cands = {tid: {"id": f"T-{i:02d}", **c} for i, (tid, c) in enumerate(sorted(candidates.items()), start=1)}
    return {"version": VERSION, "plugin": plugin, "tree_commit": tree_commit, "created_at": at, "sealed_at": None, "candidates": cands, "answers": [],
            "resolved": {}, "findings": []}


def _verdict_ok(v: object) -> bool:
    return (isinstance(v, dict) and set(v) == _VERDICT_KEYS and v["disposition"] in DISPOSITIONS and isinstance(v["reason"], str) and isinstance(v["needs_promise"], bool))


def add_answer(rec: dict, *, voice: str, test: str, dossier: str, at: str, route: str = "", model: str = "", verdict: dict | None = None, cause: str | None = None) -> dict:
    """Append one answer (a verdict, or the cause that there is none). Returns the entry; raises :class:`PanelRefused`, writing nothing."""
    if rec.get("sealed_at"):
        raise PanelRefused(f"the record is sealed ({rec['sealed_at']}): a late answer is refused")
    if voice not in VOICES:
        raise PanelRefused(f"{voice!r} is not a voice of the panel ({', '.join(VOICES)})")
    cand = rec["candidates"].get(test)
    if cand is None:
        raise PanelRefused(f"{test!r} is not a candidate of this record")
    if dossier != cand.get("dossier"):
        raise PanelRefused(f"the answer of {voice} for {test} names another dossier than the one recorded")
    if any(a["voice"] == voice and a["test"] == test for a in rec["answers"]):
        raise PanelRefused(f"{voice} already answered for {test}: a voice is asked once per test")
    if (verdict is None) == (cause is None):
        raise PanelRefused("an answer is either a verdict or a cause, never both or neither")
    if verdict is not None and not _verdict_ok(verdict):
        raise PanelRefused("the verdict is not exactly disposition, reason and needs_promise with the schema's values")
    if cause is not None and cause not in CAUSES:
        raise PanelRefused(f"unknown cause {cause!r}")
    entry = {"voice": voice, "test": test, "route": route, "model": model, "at": at, "dossier": dossier, "verdict": verdict, "cause": cause}
    rec["answers"].append(entry)
    return entry


def seal(rec: dict, at: str) -> None:
    if rec.get("sealed_at"):
        raise PanelRefused("the record is sealed already")
    rec["sealed_at"] = at


def record_hash(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def verify(rec: object) -> list[str]:
    """Problems of a record read back from disk; a record of the wrong shape is a problem, never a traceback."""
    try:
        return _verify(rec)
    except (AttributeError, TypeError, KeyError, ValueError):
        return ["the panel record has the wrong shape"]


def _verify(rec: object) -> list[str]:
    """Problems of a record read back from disk (it is never taken on its word): shape, one answer per voice and test, dossier hashes, verdict schema."""
    if not isinstance(rec, dict) or rec.get("version") != VERSION or not isinstance(rec.get("candidates"), dict) or not isinstance(rec.get("answers"), list):
        return ["the panel record has the wrong shape or version"]
    errs: list[str] = []
    for tid, cand in rec["candidates"].items():
        if not (isinstance(cand, dict) and isinstance(cand.get("dossier"), str) and isinstance(cand.get("id"), str)):
            errs.append(f"the candidate {tid} has the wrong shape")
    if errs:
        return errs
    seen: set[tuple[str, str]] = set()
    for a in rec["answers"]:
        if not isinstance(a, dict) or set(a) != _ENTRY_KEYS:
            errs.append("an answer has other fields than the record's")
            continue
        cand = rec["candidates"].get(a["test"])
        if a["voice"] not in VOICES or cand is None:
            errs.append(f"an answer names an unknown voice or test ({a['voice']}, {a['test']})")
        elif a["dossier"] != cand.get("dossier"):
            errs.append(f"the answer of {a['voice']} for {a['test']} names another dossier")
        if (a["voice"], a["test"]) in seen:
            errs.append(f"{a['voice']} answered twice for {a['test']}")
        seen.add((a["voice"], a["test"]))
        if (a["verdict"] is None) == (a["cause"] is None) or (a["verdict"] is not None and not _verdict_ok(a["verdict"])) or (a["cause"] is not None and a["cause"] not in CAUSES):
            errs.append(f"the answer of {a['voice']} for {a['test']} is neither a valid verdict nor a known cause")
    for tid, row in (rec.get("resolved") or {}).items():   # a stored outcome is checked against the votes it rests on
        if not isinstance(row, dict) or tid not in rec["candidates"]:
            errs.append(f"a resolved row names no candidate ({tid})")
            continue
        cand = rec["candidates"][tid]
        votes = {a["voice"]: a["verdict"] for a in rec["answers"] if isinstance(a, dict) and a.get("test") == tid and a.get("verdict")}
        said = {v["disposition"] for v in votes.values()}
        full = set(votes) == set(VOICES) and not cand.get("screen")
        wants = any(v.get("needs_promise") for v in votes.values())
        if row.get("outcome") in ("remove", "keep") and not (rec.get("authorization") or {}).get("on"):
            errs.append(f"{tid} is resolved as {row.get('outcome')} although the outside voices were off")
        elif row.get("outcome") == "remove" and not (full and said == {"remove"} and cand.get("eligible")):
            errs.append(f"{tid} is resolved as remove without three remove votes on an eligible, screened-clean candidate")
        elif row.get("outcome") == "keep" and not (full and said == {"keep"} and cand.get("eligible")):
            errs.append(f"{tid} is resolved as keep without three keep votes")
        elif row.get("outcome") not in ("remove", "keep", "later") or bool(row.get("needs_promise")) != (row.get("outcome") == "keep" and wants):
            errs.append(f"the resolved row of {tid} does not follow from its votes")
    return errs
