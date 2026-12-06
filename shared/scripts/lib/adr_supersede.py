#!/usr/bin/env python3
"""Mark one recorded decision as replaced by another (``--supersedes``).

Used by ``write_decision_log.py``, ``write_decision_drop.py`` and
``aggregate_decisions.py``. Entries are read by ``lib/adr_entries``. Only
:func:`mark_superseded` changes existing text, and only the ``Status`` and
``Superseded-by`` lines of the replaced entry.

No refusal here suggests recording the decision without the link or editing the
log by hand: a refused request is corrected, not worked around.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Iterable

from .adr_entries import (
    SUPERSEDED_BY_RE,
    STATUS_RE,
    STATUS_SECTION_RE,
    STATUS_WORDS,
    first_word,
    id_key,
    parse_entries,
    successors,
)
from .atomic_write import durable_atomic_write
from .file_lock import LockTimeout, file_lock


class SupersedeError(ValueError):
    """A ``--supersedes`` request that must not be applied. Nothing was written."""


#: Raised only before the log is touched: a caller may say "nothing written".
NOTHING_WRITTEN = (SupersedeError, LockTimeout)


def parse_targets(raw: str | Iterable[str]) -> list[str]:
    """``--supersedes`` values (repeatable, comma-separated) as ``ADR-N`` ids."""
    values = [raw] if isinstance(raw, str) else list(raw)
    if not all(isinstance(v, str) for v in values):
        raise SupersedeError("supersedes must be ADR ids such as ADR-012")
    out: list[str] = []
    for token in (t.strip() for v in values for t in v.split(",")):
        if not re.fullmatch(r"(?i)ADR-\d+", token):
            raise SupersedeError(
                f"supersedes: {token!r} is not an ADR id; name each replaced decision as ADR-NNN, "
                "comma-separated (design entries DR-NNN cannot be superseded this way)"
            )
        ref = token.upper()
        if id_key(ref) not in [id_key(r) for r in out]:
            out.append(ref)
    return out


def parse_drop_targets(value: object) -> list[str]:
    """The ``supersedes`` value of a decision drop: a non-empty JSON array of ids."""
    if not isinstance(value, list) or not value or not all(
        isinstance(v, str) and re.fullmatch(r"(?i)ADR-\d+", v) for v in value
    ):
        raise SupersedeError(f"supersedes must be a JSON array of ADR ids, got {value!r}")
    return parse_targets(value)


def resolve_targets(content: str, targets: list[str], successor: str = "") -> list[str]:
    """The targets as their headings spell them, or :class:`SupersedeError`.

    A target must exist exactly once and must not already be replaced by a
    decision other than ``successor``.
    """
    if not targets:
        return []
    entries = parse_entries(content)
    replaced = successors(entries)
    out: list[str] = []
    for target in targets:
        found = [e for e in entries if e.key == id_key(target)]
        if not found:
            raise SupersedeError(
                f"supersedes: {target} is not in decision_log.md (a decision still waiting for a release has no "
                "number yet, and a heading inside a code block does not count). If it was released "
                "after this branch started, the branch is behind main: merge main first"
            )
        if len(found) > 1:
            raise SupersedeError(
                f"supersedes: {target} appears {len(found)} times in decision_log.md; "
                "the duplicate entries have to be resolved first"
            )
        others = [r for r in replaced.get(found[0].key, []) if not successor or id_key(r) != id_key(successor)]
        if others:
            raise SupersedeError(
                f"supersedes: {found[0].ref} is already superseded by {', '.join(others)}; "
                "a decision that replaces that newer one names it instead"
            )
        out.append(found[0].ref)
    return out


def drop_targets(content: str, data: dict) -> list[str]:
    """What the release has to mark for this drop, or :class:`SupersedeError`:
    the drop is then kept. Nothing is ever deleted on a guess; when a successor
    of a target carries the drop's own ``Run-ID``, the reason says to compare."""
    if "supersedes" not in data:
        return []
    targets = parse_drop_targets(data["supersedes"])
    try:
        return resolve_targets(content, targets)
    except SupersedeError as exc:
        entries = parse_entries(content)
        replaced, wanted = successors(entries), {id_key(t) for t in targets}
        newer = {id_key(r) for key in wanted for r in replaced.get(key, [])}
        mark = f"- **Run-ID:** {data.get('run_id')}"
        same = [e.ref for e in entries if e.key in newer and mark in [t.rstrip() for _, t in e.body]]
        if not same:
            raise
        raise SupersedeError(
            f"{exc}. This drop may already be recorded as {', '.join(same)} (same Run-ID): "
            "compare the two before deleting the drop"
        ) from exc


def check_against_project(project_root: Path, raw: str | Iterable[str]) -> list[str]:
    """Targets checked against the project's log as it is now (drop writer)."""
    log = Path(project_root) / ".shipwright" / "agent_docs" / "decision_log.md"
    content = log.read_text(encoding="utf-8") if log.is_file() else ""
    return resolve_targets(content, parse_targets(raw))


def mark_superseded(content: str, targets: list[str], successor: str) -> str:
    """``content`` with each target carrying exactly one ``Status: superseded``
    and one ``Superseded-by: <successor>`` line, directly under its heading."""
    for target in targets:
        entry = next((e for e in parse_entries(content) if e.key == id_key(target)), None)
        if entry is None:
            raise SupersedeError(f"supersedes: {target} is not in decision_log.md")
        lines = content.splitlines(keepends=True)
        drop: set[int] = set()
        for pos, (i, line) in enumerate(entry.body):
            if STATUS_RE.match(line) or SUPERSEDED_BY_RE.match(line):
                drop.add(i)
            elif STATUS_SECTION_RE.match(line):
                drop.add(i)
                for j, below in entry.body[pos + 1:]:
                    if not below.strip():
                        drop.add(j)
                        continue
                    if first_word(below) in STATUS_WORDS:
                        drop.add(j)
                    break
        eol = "\r\n" if lines[entry.start].endswith("\r\n") else "\n"
        if not lines[entry.start].endswith("\n"):
            lines[entry.start] += eol
        at = entry.start + 1
        if at < len(lines) and not lines[at].strip():
            at += 1
        fields = [f"- **Status:** superseded{eol}", f"- **Superseded-by:** {successor}{eol}"]
        head = [line for i, line in enumerate(lines[:at]) if i not in drop]
        tail = [line for i, line in enumerate(lines[at:], start=at) if i not in drop]
        content = "".join(head + fields + tail)
    return content


def log_lock_path(log_path: Path) -> str:
    """The one lock for a read-modify-write of ``decision_log.md``, in the
    ignored ``.shipwright/locks/`` so a customer's tree gains no untracked file."""
    return str(log_path.parent.parent / "locks" / "decision_log.lock")


def read_log(log_path: Path, header: str) -> str:
    """The log exactly as it is on disk (no newline translation)."""
    return log_path.read_bytes().decode("utf-8") if log_path.exists() else header


def add_entry(content: str, entry: str) -> str:
    """``content`` plus ``entry`` written with the log's own line ending."""
    eol = "\r\n" if content.count("\r\n") * 2 > content.count("\n") else "\n"
    return content + entry.replace("\r\n", "\n").replace("\n", eol)


def write_log(log_path: Path, content: str) -> None:
    """Replace the log atomically, bytes as given."""
    durable_atomic_write(log_path, content)


def append_locked(
    log_path: Path,
    header: str,
    supersedes: Iterable[str] | str | None,
    next_number: Callable[[str], int],
    render: Callable[[int, list[str]], str],
) -> tuple[int, list[str]]:
    """Append one entry under the decision-log lock and mark what it replaces.

    Every check runs before the single write: a refusal leaves the log as it was.
    ``aggregate_decisions.py`` holds the same lock for its release pass.
    """
    targets = [] if supersedes is None else parse_targets(supersedes)
    with file_lock(log_lock_path(log_path), timeout_seconds=10.0):
        content = read_log(log_path, header)
        targets = resolve_targets(content, targets)
        number = next_number(content)
        write_log(log_path, mark_superseded(add_entry(content, render(number, targets)), targets, f"ADR-{number:03d}"))
    return number, targets
