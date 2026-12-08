"""The change history as a dashboard block (intent pyramid U6d).

``change-history.md`` used to list every commit; the question a reader has is "what changed
where, and how much of it did the AI write?". This block answers it from two sources that already
exist: the recorded work events (changes per capability, last 30 days and all time) and the git
history (AI share: a commit counts when its author or a ``Co-authored-by`` trailer names Claude,
``CommitEntry.is_ai_assisted``). Released
changes are in ``CHANGELOG.md``, every commit is ``git log``.

Rules, all pinned in ``tests/test_change_activity.py``:

* A capability is a **declared** capability of the intent report (``report["capabilities"]``), the
  same rule the intent report itself uses: a requirement whose capability is empty or not declared
  in ``intent.md`` is *Unassigned*. There is no second derivation of capabilities here.
* An event counts once under every capability its affected requirements belong to; and only under
  *Unassigned* when none of its requirements belongs to a declared capability (or it names none),
  so the capability rows and the Unassigned row never count one event twice for the same reason. A capability with no event
  still gets its row, with zeros.
* "Last 30 days" is measured against the document's pinned ``data.timestamp`` (the newest event),
  never the wall clock, so two renders over the same data are byte-identical. Without a pinned
  timestamp the window column says ``n/a``.
* An empty commit list while events exist means the git history could not be read (the collector
  returns ``[]`` on its timeout); the block says so instead of printing a 0% share.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING

# shared/scripts holds history_marker (outside the `lib/` namespace, ADR-045).
_SHARED_SCRIPTS = Path(__file__).resolve().parents[4] / "shared" / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from history_marker import AI_SHARE_UNAVAILABLE  # noqa: E402

if TYPE_CHECKING:
    from scripts.lib.data_collector import ComplianceData

WINDOW_DAYS = 30
UNASSIGNED_LABEL = "Unassigned (no declared capability)"


def _parse(stamp: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _cell(text: object) -> str:
    from markdown_table import escape_cell  # noqa: PLC0415 - shared/scripts is on sys.path (compliance_report)

    return escape_cell(text)


def _event_capabilities(event, fr_capability: dict[str, str | None]) -> set[str | None]:
    """The declared capabilities an event touched; ``None`` stands for Unassigned."""
    caps = {fr_capability.get(fr) for fr in event.affected_frs}
    declared = caps - {None}
    return declared or {None}


def activity_rows(data: ComplianceData, declared: list[tuple[str, str]]) -> list[tuple[str, int | None, int]]:
    """``(label, events in the window or None, events all time)`` per declared capability, then Unassigned."""
    ids = {cap_id for cap_id, _name in declared}
    fr_capability = {r.id: (r.capability if r.capability in ids else None) for r in data.requirements}
    reference = _parse(data.timestamp or "")
    since = reference - timedelta(days=WINDOW_DAYS) if reference else None
    total: dict[str | None, int] = {}
    recent: dict[str | None, int] = {}
    for event in data.work_events:
        stamp = _parse(event.timestamp)
        in_window = since is not None and stamp is not None and since <= stamp <= reference
        for cap in _event_capabilities(event, fr_capability):
            total[cap] = total.get(cap, 0) + 1
            recent[cap] = recent.get(cap, 0) + (1 if in_window else 0)
    window = (lambda cap: recent.get(cap, 0)) if since is not None else (lambda cap: None)
    rows = [(f"{cap_id} {name}".strip(), window(cap_id), total.get(cap_id, 0)) for cap_id, name in declared]
    if None in total or not declared:
        rows.append((UNASSIGNED_LABEL if declared else "All changes (no capabilities declared)", window(None), total.get(None, 0)))
    return rows


def ai_share_line(data: ComplianceData) -> str:
    """The AI attribution sentence, honest about an unreadable git history."""
    commits = data.commits
    if not commits:
        if data.work_events:
            return AI_SHARE_UNAVAILABLE
        return "AI share: no commits found in git history."
    ai = sum(1 for c in commits if c.is_ai_assisted)
    return (f"AI share: {ai} of {len(commits)} commits ({round(100 * ai / len(commits))}%) name Claude as author or "
            "co-author; the other commits are human-authored.")


def change_activity_lines(data: ComplianceData, report: dict) -> list[str]:
    """The folded block's lines; empty when there is neither a recorded event nor a commit."""
    if not data.work_events and not data.commits:
        return []
    declared = [(c["id"], c.get("name", "")) for c in (report.get("capabilities") or [])]
    reference = (data.timestamp or "")[:10]
    window = f"last {WINDOW_DAYS} days up to {reference}" if reference else f"last {WINDOW_DAYS} days"
    rows = activity_rows(data, declared)
    lines = [
        f"Recorded work events per capability ({window}, and all time). An event counts under every "
        "capability its requirements belong to.",
        "",
        f"| Capability | Last {WINDOW_DAYS} days | All time |",
        "|---|---|---|",
        *(f"| {_cell(label)} | {'n/a' if recent is None else recent} | {total} |" for label, recent, total in rows),
        "",
        ai_share_line(data),
        "",
        "Released changes: [CHANGELOG.md](../../CHANGELOG.md); every commit: `git log`.",
    ]
    return lines
