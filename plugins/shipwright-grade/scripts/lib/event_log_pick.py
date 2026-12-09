"""event_log_pick — choose between the old single event log and the per-run event files by their content.

A fresh clone sets every file's modification time at checkout, so a choice made by file dates can
differ between a folder and a clone of the same commit (finding F-08). The choice is made here from
the recorded events: the file holding the event with the newest ``ts`` wins. Nothing here reads a
file date, so the same content always gives the same answer.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path


def _parse_ts(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        when = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def newest_event_time(text: str, split_records: Callable) -> datetime | None:
    """The newest ``ts`` among the events in ``text`` (a bounded tail read), or ``None`` when none carries one."""
    newest = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        records, _rest = split_records(line)
        for rec in records:
            when = _parse_ts(rec.get("ts")) if isinstance(rec, dict) else None
            if when is not None and (newest is None or when > newest):
                newest = when
    return newest


def pick(legacy: Path | None, drops: list[Path], read_tail: Callable[[Path], str], split_records: Callable) -> Path | None:
    """The file whose newest event is newest. The old log keeps a tie and a log without timestamps; among drops the name breaks a tie."""
    def when(path: Path) -> datetime | None:
        return newest_event_time(read_tail(path), split_records)

    best, best_when = None, None
    for path in sorted(drops, key=lambda p: p.name):
        w = when(path)
        if w is not None and (best_when is None or w >= best_when):
            best, best_when = path, w
    if legacy is None:
        return best if best is not None else (max(drops, key=lambda p: p.name) if drops else None)
    legacy_when = when(legacy)
    if best is not None and (legacy_when is None or best_when > legacy_when):
        return best
    return legacy
