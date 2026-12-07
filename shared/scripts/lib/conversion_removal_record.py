"""Which tests the panel resolved ``remove``, read from a record that is checked again by every command that reads it (campaign dfp-binding, unit G13).

``removals(record)`` is the only way a ``Wt-T-nn`` unit comes to exist or a removal comes to be allowed: the record must pass ``conversion_panel_record.verify``,
be sealed, and each ``remove`` row must carry a ``T-nn`` id used once and a test id of the plain ``path.py::name`` shape (it goes into a unit's text and a
file name). ``extend`` keeps a copy of the record in the campaign directory (``panel.recorded.json``) and binds its hash into ``decisions.resolved.json``;
``load_copy`` reads it back and refuses a copy that no longer hashes as recorded. A panel unit that failed leaves no copy, so there is no removal at all.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from lib import conversion_ids
from lib import conversion_panel_record as prec

__all__ = ["PANEL_COPY", "load_copy", "parse", "removals", "safe_test_id"]

PANEL_COPY = "panel.recorded.json"
_TEST_ID = re.compile(r"^[^\s`:\\\"']+\.py(?:::[^\W\d]\w*)+\Z")


def safe_test_id(test_id: object) -> bool:
    """A repo-relative ``path.py::name`` (or ``::Class::name``): no space, quote or backtick, no absolute path, no ``..``."""
    text = str(test_id)
    return bool(_TEST_ID.match(text)) and not text.startswith(("/", "-")) and ".." not in text.split("::", 1)[0].split("/")


def parse(data: bytes) -> dict:
    """A sealed, sound record from its bytes; ``ValueError`` otherwise."""
    rec = json.loads(data.decode("utf-8-sig"))
    if (problems := prec.verify(rec)):
        raise ValueError("the panel record is not sound: " + "; ".join(problems))
    if not rec.get("sealed_at"):
        raise ValueError("the panel record is not sealed")
    return rec


def removals(rec: dict) -> list[tuple[str, str]]:
    """``[(T-nn, test id)]`` of the rows resolved ``remove``, sorted by id; ``ValueError`` when the record cannot be trusted to name them."""
    if (problems := prec.verify(rec)) or not rec.get("sealed_at"):
        raise ValueError("the panel record is not sound and sealed" + (": " + "; ".join(problems) if problems else ""))
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for test, row in (rec.get("resolved") or {}).items():
        if row.get("outcome") != "remove":
            continue
        tid = rec["candidates"][test]["id"]
        if not conversion_ids.is_test_row(tid) or tid in seen:
            raise ValueError(f"the panel record's id {tid!r} is not a T-nn used once")
        if not safe_test_id(test):
            raise ValueError(f"the panel record names a test {test!r} that is not of the form path.py::name")
        seen.add(tid)
        out.append((tid, test))
    return sorted(out)


def load_copy(campaign_dir: Path, expected_sha256: str) -> dict:
    """The campaign directory's copy of the record, only when it hashes as ``decisions.resolved.json`` says."""
    path = campaign_dir / PANEL_COPY
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"{path} is missing or unreadable ({exc})") from exc
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError(f"{path} no longer hashes as recorded")
    return parse(data)
