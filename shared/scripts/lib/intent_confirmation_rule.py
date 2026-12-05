"""The F11 rule over confirmation records (campaign intent-pyramid, U2a1).

Split from ``intent_confirmation.py`` (hashing, preview check, record writing) to keep both under the
300-line cap. Pure: it takes the committed ``intent.md`` text and the drop files' text.
"""

from __future__ import annotations

import json

from lib import intent_confirmation as ic
from lib.intent_confirmation import ACCEPTING, OLD_WRITERS, WRITER, doc_digest, element_hash, elements_of, is_verified, line_hash
from lib.intent_parser import parse_intent


def _trusted_records(files: dict[str, str]) -> tuple[list[tuple[str, int, dict]], list[str]]:
    problems: list[str] = []
    trusted: list[tuple[str, int, dict]] = []
    for name in sorted(files):
        if "/" in name:
            problems.append(f"{name}: a record file must sit directly in the confirmation folder")
            continue
        prev: str | None = None
        recs: list[tuple[str, int, dict]] = []
        broken = False
        for i, line in enumerate(ln for ln in files[name].split("\n") if ln.strip()):
            try:
                rec = json.loads(line)
            except ValueError:
                rec = None
            if not isinstance(rec, dict):
                problems.append(f"{name} line {i + 1}: not a record (chain broken)")
                broken = True
                break
            if rec.get("prev_record_sha256") != prev:
                problems.append(f"{name} line {i + 1}: chain broken (a record was edited, deleted or inserted)")
                broken = True
                break
            if rec.get("writer") not in (WRITER, *OLD_WRITERS) or not rec.get("tool_use_id"):
                problems.append(f"{name} line {i + 1}: not written by the confirmation hook")
                broken = True
                break
            prev = line_hash(line)
            recs.append((name, i, rec))
        if not broken:
            trusted += recs
    return trusted, problems


def _latest(trusted: list[tuple[str, int, dict]]) -> dict[str, tuple[dict, dict]]:
    """The LATEST trusted record (by ts) per element id, with that id's entry: what F11 and ``confirm`` both read."""
    latest: dict[str, tuple[dict, dict]] = {}
    for _name, _i, rec in sorted(trusted, key=lambda t: (str(t[2].get("ts")), t[0], t[1])):
        for entry in rec.get("elements") or []:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                latest[entry["id"]] = (rec, entry)
    return latest


def latest_by_id(files: dict[str, str]) -> dict[str, tuple[dict, dict]]:
    """Public form of the rule's "latest record per id" over the trusted records of ``files`` (the same chain and writer checks)."""
    return _latest(_trusted_records(files)[0])


def evaluate(intent_text: str, files: dict[str, str]) -> list[str]:
    """Problems with the committed ``intent.md`` and its confirmation drop files; empty means clean.

    Per ``confirmed`` element the LATEST trusted record (by ts) must be verified (or a digest-only record whose
    digest is the file's), an accept, with an element hash equal to the committed text. An edit, a reject or a
    record about other text is red. An unticked multi-select candidate must not remain in the file.
    ``assumption`` elements need no record.
    """
    try:
        doc = parse_intent(intent_text)
    except ValueError as exc:
        return [f"cannot verify: intent.md is unparseable ({exc})"]
    trusted, problems = _trusted_records(files)
    latest = _latest(trusted)
    digest = doc_digest(doc)
    present = {e["id"] for e in elements_of(doc)}
    for el in elements_of(doc):
        if el["status"] != "confirmed":
            continue
        eid = el["id"]
        if eid not in latest:
            problems.append(f"{eid}: confirmed with no recorded confirmation")
            continue
        rec, entry = latest[eid]
        if rec.get("mode") == "digest_only":
            if ic.PREVIEWS_IN_PAYLOAD:
                problems.append(f"{eid}: a digest-only record, which the hook cannot write while previews are in the payload")
            elif rec.get("doc_digest") != digest:
                problems.append(f"{eid}: digest-only record is for another version of the file")
        elif not is_verified(rec):
            why = rec.get("verify_note") or ("written by an older recorder or without a question hash" if rec.get("verified") is True else "preview did not match the file")
            problems.append(f"{eid}: latest record is not verified ({why})")
        if rec.get("action") == "edit":
            problems.append(f"{eid}: the latest record is an edit and no change-flow record follows it")
        elif rec.get("action") not in ACCEPTING:
            problems.append(f"{eid}: the latest answer is {rec.get('action')!r}, not an accept")
        if entry.get("selected") is False:
            problems.append(f"{eid}: unselected in its last multi-select but still confirmed")
        if entry.get("sha256") != element_hash(el):
            problems.append(f"{eid}: text or name changed after it was confirmed (hash mismatch)")
    for eid, (_rec, entry) in latest.items():
        if entry.get("selected") is False and eid in present:
            problems.append(f"{eid}: unticked in the dialog but still in intent.md")
    return problems


def _new_records(files: dict[str, str], base_files: dict[str, str]) -> list[dict]:
    """Trusted records this branch added (lines past the merge-base's line count of the same file), oldest first."""
    trusted, _problems = _trusted_records(files)
    seen = {name: len([ln for ln in text.split("\n") if ln.strip()]) for name, text in base_files.items()}
    fresh = [(str(rec.get("ts")), name, i, rec) for name, i, rec in trusted if i >= seen.get(name, 0)]
    return [rec for _ts, _n, _i, rec in sorted(fresh, key=lambda t: t[:3])]


def _fresh_by_id(files: dict[str, str], base_files: dict[str, str]) -> dict[str, tuple[dict, dict]]:
    """The LATEST trusted record of this branch per element id (verified or not: a later 'no' must not be skipped)."""
    latest: dict[str, tuple[dict, dict]] = {}
    for rec in _new_records(files, base_files):
        for entry in rec.get("elements") or []:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                latest[entry["id"]] = (rec, entry)
    return latest


def evaluate_change(base_text: str | None, intent_text: str | None, files: dict[str, str], base_files: dict[str, str]) -> list[str]:
    """Problems with elements this branch CHANGED (U2c). An element ``confirmed`` at the merge-base that is now reworded,
    demoted (any status but ``confirmed``) or removed needs the LATEST record of this branch for it to say so (the later
    answer wins, verified or not): a reworded element, an accept whose hash is the new text; a demotion with the same text,
    a verified reject of that text (an accept of it would confirm it, not demote it); a removal, an unticked non-goal candidate (a verified multi-select ``select``
    whose hash is the removed text; the builder has no question for removing a capability, scenario or intent text, so that
    stays red until U2b adds one). ``evaluate`` already holds a still-``confirmed`` element to its latest record. A new file
    adds nothing; an unparseable merge-base is "cannot verify"; ``intent_text`` ``None`` means the file was deleted.
    Limit: a record file copied under a new name from older history looks new (tamper-evident, not tamper-proof).
    """
    if base_text is None:
        return []
    try:
        old = parse_intent(base_text)
    except ValueError as exc:
        return [f"cannot verify: intent.md at the merge-base is unparseable ({exc})"]
    try:
        new = parse_intent(intent_text) if intent_text is not None else None
    except ValueError:
        return []                          # the committed file is red through evaluate()
    now = {e["id"]: e for e in elements_of(new)} if new else {}
    latest = _fresh_by_id(files, base_files)
    problems = []
    for el in elements_of(old):
        if el["status"] != "confirmed":
            continue
        eid, cur, got = el["id"], now.get(el["id"]), latest.get(el["id"])
        rec, entry = got if got else ({}, {})
        sound = bool(got) and is_verified(rec) and entry.get("selected") is not False
        if cur is None:
            if not (bool(got) and is_verified(rec) and rec.get("action") == "select" and entry.get("selected") is False
                    and eid.startswith("NG-") and entry.get("sha256") == element_hash(el)):
                problems.append(f"{eid}: a confirmed element was removed with no verified record of this branch (only an unticked non-goal candidate backs a removal today: "
                                "no dialog exists for removing a capability, scenario or intent text, so leave it and ask the operator)")
        elif cur["status"] != "confirmed":
            reworded = element_hash(cur) != element_hash(el)
            wanted = ACCEPTING if reworded else ("reject",)          # an accept of the SAME text would confirm it again, not demote it
            if not (sound and rec.get("action") in wanted and entry.get("sha256") == element_hash(cur)):
                what = "reworded and set back" if reworded else "set back"
                problems.append(f"{eid}: a confirmed element was {what} to {cur['status']} with no verified {'accepting ' if reworded else ''}record of this branch for its text "
                                "(answer the change question; a record written in another worktree is not found: the hook records into the session's tree)")
    return problems
