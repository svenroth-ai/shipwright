"""The F11 rule over confirmation records (campaign intent-pyramid, U2a1).

Split from ``intent_confirmation.py`` (hashing, preview check, record writing) to keep both under the
300-line cap. Pure: it takes the committed ``intent.md`` text and the drop files' text.
"""

from __future__ import annotations

import json

from lib import intent_confirmation as ic
from lib.intent_confirmation import ACCEPTING, WRITER, doc_digest, element_hash, elements_of, line_hash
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
            if rec.get("writer") != WRITER or not rec.get("tool_use_id"):
                problems.append(f"{name} line {i + 1}: not written by the confirmation hook")
                broken = True
                break
            prev = line_hash(line)
            recs.append((name, i, rec))
        if not broken:
            trusted += recs
    return trusted, problems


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
    trusted.sort(key=lambda t: (str(t[2].get("ts")), t[0], t[1]))
    latest: dict[str, tuple[dict, dict]] = {}
    for _name, _i, rec in trusted:
        for entry in rec.get("elements") or []:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                latest[entry["id"]] = (rec, entry)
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
        elif rec.get("verified") is not True:
            problems.append(f"{eid}: latest record is not verified ({rec.get('verify_note') or 'preview did not match the file'})")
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
