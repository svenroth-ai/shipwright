"""Event and triage lookups behind the RTM's status words (moved out of ``rtm_generator``).

Pure helpers, no rendering: the latest event that recorded a test count, and the open
triage items keyed by FR with their deep-link text. ``rtm_generator`` is a grandfathered
file, so what ``_rtm_capability_view`` needs lives here and the old copies are gone.
"""

from __future__ import annotations

import re
import warnings
from datetime import datetime
from pathlib import Path

# Where the triage inbox lives relative to the RTM's own output directory
# (.shipwright/compliance/). The aggregator stamps stable `<a id="trg-XXX">` anchors.
_TRIAGE_INBOX_REL = "../agent_docs/triage_inbox.md"

# Triage ids follow `trg-<hex>` (see `shared/scripts/triage.py:_generate_id`); validated
# before interpolating into a markdown link so a malformed wire value cannot break the href.
_TRIAGE_ID_RE = re.compile(r"^trg-[0-9a-f]{4,16}$")


def open_triage_by_fr(project_root: Path) -> dict[str, list[dict]]:
    """``{fr_id: [open triage items]}`` keyed by the B0 cross-link field ``frId``.

    Only ``status == "triage"`` items count (promoted / dismissed / snoozed are terminal).
    Lazy import: a minimal env without ``shared/scripts`` on ``sys.path`` renders without it.
    """
    try:
        from triage import read_all_items  # noqa: PLC0415
    except ImportError:
        return {}
    by_fr: dict[str, list[dict]] = {}
    try:
        for item in read_all_items(project_root):
            fr_id = item.get("frId")
            if item.get("status") == "triage" and isinstance(fr_id, str) and fr_id:
                by_fr.setdefault(fr_id, []).append(item)
    except Exception:  # noqa: BLE001 - an RTM render never crashes on a triage read
        return {}
    return by_fr


def render_triage_links(items: list[dict]) -> str:
    """``[trg-XXX](...#trg-XXX)`` for each item, sorted by id so repeated renders are byte-identical."""
    parts = []
    for item in sorted(items, key=lambda i: i.get("id", "")):
        item_id = item.get("id", "")
        if isinstance(item_id, str) and _TRIAGE_ID_RE.match(item_id):
            parts.append(f"[{item_id}]({_TRIAGE_INBOX_REL}#{item_id})")
    return ", ".join(parts)


def _parse_iso_ts(ts: str) -> datetime | None:
    """ISO-8601 -> aware datetime; ``None`` (plus a warning) on malformed input."""
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        warnings.warn(f"RTM: malformed event timestamp skipped: {ts!r}", stacklevel=2)
        return None


def latest_tested_event(tested):
    """The event with the max *parsed* timestamp of ``tested`` (events that recorded a test count).

    List order is unreliable (``event_amended`` rewrites, multi-machine use), so the
    timestamp decides; events whose timestamp will not parse are skipped, and when none
    parse the last in list order is used.
    """
    parsed = [(we, _parse_iso_ts(we.timestamp)) for we in tested]
    parseable = [(we, dt) for we, dt in parsed if dt is not None]
    return max(parseable, key=lambda p: p[1])[0] if parseable else tested[-1]


__all__ = ["latest_tested_event", "open_triage_by_fr", "render_triage_links"]
