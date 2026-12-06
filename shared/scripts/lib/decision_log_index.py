#!/usr/bin/env python3
"""Render and refresh ``.shipwright/agent_docs/decision_log_index.md``.

Same treatment as the ADR spec folder's ``INDEX.md`` (``lib/adr_index.py``,
ADR-116): a pure ``render_decision_log_index`` + a writing
``rebuild_decision_log_index``, so a byte-equality drift guard is possible.
Two producers refresh it — the direct-append path (``write_decision_log.py``,
used by plan/build/deploy) and the release-time fold
(``aggregate_decisions.py``) — because either one can be the last thing to
change ``decision_log.md`` before a commit lands.

Two renders of the one log (``lib/adr_entries`` reads it):
``decision_log_index.md`` lists the decisions IN FORCE, one short row each, no
links; ``decision_log_index_superseded.md`` beside it lists the rest. A decision
is out of force when something replaces it (its own ``Superseded-by``, a later
entry's ``Supersedes`` field or ``(supersedes ADR-NNN)`` title marker) or its
``Status`` is superseded, deprecated or rejected. The second file is created only
once there is something to list. Entries include design's ``### DR-NNN``.
"""

from __future__ import annotations

from pathlib import Path

from .adr_entries import RETIRED_STATUSES, Entry, parse_entries, successors
from .atomic_write import durable_atomic_write
from .file_lock import LockTimeout, file_lock

DECISION_LOG_PATH = ".shipwright/agent_docs/decision_log.md"
DECISION_LOG_FILENAME = "decision_log.md"
DECISION_LOG_INDEX_FILENAME = "decision_log_index.md"
SUPERSEDED_INDEX_FILENAME = "decision_log_index_superseded.md"

#: Regen tool path, relative to the SHARED ROOT — see ``adr_index.REGEN_COMMAND``
#: for why ``{shared_root}`` stays unresolved in the rendered header.
REGEN_TOOL_RELPATH = "scripts/tools/rebuild_decision_log_index.py"
REGEN_COMMAND = f"uv run {{shared_root}}/{REGEN_TOOL_RELPATH} --project-root ."


def regen_command_resolved() -> str:
    """:data:`REGEN_COMMAND` with ``{shared_root}`` filled in from this file."""
    shared_root = Path(__file__).resolve().parents[2]
    return REGEN_COMMAND.replace("{shared_root}", shared_root.as_posix())


TITLE_MAX_BYTES = 85  # with id and date a row stays under 125 bytes (brief 6c-7)


def _entries(text: str) -> list[tuple[str, str, str]]:
    """``(kind, num, title)`` for every decision entry outside code fences."""
    return [(e.kind, e.num, e.title) for e in parse_entries(text)]


def _cap_title(title: str) -> str:
    """At most :data:`TITLE_MAX_BYTES` UTF-8 bytes, cut between characters."""
    raw = title.encode("utf-8")
    if len(raw) <= TITLE_MAX_BYTES:
        return title
    marker = "…"
    head = raw[:TITLE_MAX_BYTES - len(marker.encode("utf-8"))].decode("utf-8", "ignore")
    return head.rstrip() + marker


def _row(entry: Entry) -> str:
    # DR entries are design-round decisions with their own numbering.
    ref = f"{entry.ref} (design)" if entry.kind == "DR" else entry.ref
    return f"- {ref} {entry.date or 'undated'} {_cap_title(entry.title)}".rstrip()


def _split(text: str) -> tuple[list[str], list[str]]:
    """``(rows in force, rows out of force)`` in file order."""
    entries = parse_entries(text)
    replaced = successors(entries)
    in_force: list[str] = []
    retired: list[str] = []
    for entry in entries:
        by = replaced.get(entry.key)
        if by:
            retired.append(f"{_row(entry)} (superseded by {', '.join(by)})")
        elif entry.status in RETIRED_STATUSES:
            retired.append(f"{_row(entry)} ({entry.status})")
        elif entry.superseded_by:  # names no decision: F3 reports it, it is still not in force
            retired.append(f"{_row(entry)} (superseded)")
        else:
            in_force.append(_row(entry))
    return in_force, retired


def _document(title: str, notes: list[str], rows: list[str], empty: str) -> str:
    head = [title, "", *notes, "", f"_Regenerate:_ `{REGEN_COMMAND}`", ""]
    return "\n".join([*head, *(rows or [empty]), ""])


def render_decision_log_index(text: str) -> str:
    """The decisions in force, for ``decision_log.md``'s ``text``. Pure, LF-only."""
    in_force, retired = _split(text)
    notes = [
        "_Auto-generated, do not edit. Only decisions in force. Read an entry by",
        "searching `decision_log.md` for its `### ADR-NNN` heading._",
    ]
    if retired:
        notes.append(f"_Superseded and retired decisions: `{SUPERSEDED_INDEX_FILENAME}`._")
    empty = "_No decision is in force._" if retired else (
        "_No decisions yet. Add one via `write_decision_log.py` and regenerate._"
    )
    return _document("# Decision Log — INDEX", notes, in_force, empty)


def render_superseded_index(text: str) -> str:
    """The decisions no longer in force, with what replaced each."""
    _, retired = _split(text)
    notes = [
        "_Auto-generated, do not edit. Superseded, deprecated and rejected decisions:",
        "history, not rules. The in-force list is `decision_log_index.md`._",
    ]
    return _document("# Decision Log — superseded and retired", notes, retired, "_None._")


def has_retired(text: str) -> bool:
    return bool(_split(text)[1])


def rebuild_decision_log_index(project_root: Path | str) -> Path | None:
    """Refresh both decision-log indexes for ``project_root``. Returns the
    in-force index path, or ``None`` when ``decision_log.md`` does not exist.

    A missing ``decision_log.md`` is a strict no-op — never minted for a repo
    that has not recorded a decision yet. Lock + :func:`durable_atomic_write`
    mirror ``lib.adr_index.rebuild_adr_index`` exactly: two producers
    (``write_decision_log.py``, ``aggregate_decisions.py``) can race, and the
    LF-exact write matters the same way on a CRLF Windows working tree.

    Raises :class:`LockTimeout` (a ``RuntimeError``, not an ``OSError``) if the
    index lock cannot be taken — callers treating a refresh as best-effort
    must catch both.
    """
    project_root = Path(project_root)
    log_path = project_root / DECISION_LOG_PATH
    if not log_path.is_file():
        return None
    index_path = log_path.parent / DECISION_LOG_INDEX_FILENAME
    superseded_path = log_path.parent / SUPERSEDED_INDEX_FILENAME
    lock_path = project_root / ".shipwright" / "locks" / "decision_log_index.lock"
    with file_lock(str(lock_path), timeout_seconds=10.0):
        text = log_path.read_text(encoding="utf-8")
        durable_atomic_write(index_path, render_decision_log_index(text))
        if superseded_path.exists() or has_retired(text):
            durable_atomic_write(superseded_path, render_superseded_index(text))
    return index_path


def refresh_best_effort(project_root: Path | str) -> str | None:
    """Refresh the index, returning a warning message instead of raising.

    Mirrors ``lib.adr_index.refresh_best_effort``'s fail-soft contract: a
    stale index must never undo work the caller already committed to, but the
    failure must be loud, not silent.
    """
    try:
        rebuild_decision_log_index(project_root)
    except (OSError, LockTimeout, UnicodeDecodeError) as exc:
        return (
            f"refreshing .shipwright/agent_docs/{DECISION_LOG_INDEX_FILENAME} "
            f"failed: {exc}\n         The index is now stale and the drift "
            f"guard will fail. Regenerate it with:\n         "
            f"{regen_command_resolved()}"
        )
    return None
