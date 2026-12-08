"""The two answers every decision drop gives: what it replaces, and what it records.

``write_decision_drop.py`` and the finalize bundle check them before anything is
written; ``aggregate_decisions.py`` checks what a drop stored. Code checks that
the answers exist and fit together; whether they are right is review's job.
"""

from __future__ import annotations

import re
from typing import Iterable

from .adr_entries import has_supersede_marker
from .adr_retention import RETENTION_RULE
from .adr_supersede import parse_targets

KINDS = ("decision", "finished-work")
FINISHED_WORK = "finished-work"
NONE = "none"

_ASK_SUPERSEDES = (
    "--supersedes is required: does this replace an earlier decision? The decisions in force are listed in "
    ".shipwright/agent_docs/decision_log_index.md (read a candidate under its ### ADR-NNN heading in "
    "decision_log.md). Pass --supersedes ADR-NNN[,ADR-NNN], or --supersedes none: replacing nothing is a "
    "valid answer."
)
_ASK_KIND = (
    f"--kind is required: --kind decision, or --kind finished-work (full text in the log, no line in the "
    f"in-force index). {RETENTION_RULE}"
)
_FINISHED_REPLACES = (
    "a finished-work record cannot replace a decision. A run that replaces a decision is a decision: "
    "pass --kind decision. Pass --supersedes none only if it truly replaces nothing."
)
_TITLE_REPLACES = (
    "the title carries a (supersedes ADR-N) marker, which retires that decision, and a finished-work "
    "record cannot replace a decision. A run that replaces a decision is a decision: pass --kind decision. "
    "If it truly replaces nothing, take the marker out of the title."
)


def check_answers(supersedes: str | Iterable[str] | None, kind: str | None, title: str | None = None) -> list[str]:
    """The replaced ADR ids (empty for ``none``), or :class:`ValueError` naming every problem."""
    values = [] if supersedes is None else list(supersedes) if isinstance(supersedes, (list, tuple)) else [supersedes]
    missing = ([] if values else [_ASK_SUPERSEDES]) + ([] if kind else [_ASK_KIND])
    if missing:
        raise ValueError("\n".join(missing))
    if kind not in KINDS:
        raise ValueError(f"--kind {kind!r} is not one of {', '.join(KINDS)}")
    if kind == FINISHED_WORK and isinstance(title, str) and has_supersede_marker(title):
        raise ValueError(_TITLE_REPLACES)
    tokens = [t.strip().lower() for v in values for t in str(v).split(",")]
    if NONE in tokens:
        if set(tokens) != {NONE}:
            raise ValueError("supersedes: none cannot be combined with ADR ids")
        return []
    targets = parse_targets(values)
    if kind == FINISHED_WORK:
        raise ValueError(_FINISHED_REPLACES)
    return targets


def is_finished_work(data: dict) -> bool:
    """What a stored drop records. A drop written before the question is a
    decision; stored answers that contradict each other raise (the drop is kept)."""
    if "supersedes" in data and "supersedes_none" in data:
        raise ValueError("the drop says both supersedes and supersedes_none")
    if data.get("supersedes_none", True) is not True:
        raise ValueError("supersedes_none can only be true")
    if "kind" not in data:
        return False
    if data["kind"] not in KINDS:
        raise ValueError(f"kind {data['kind']!r} is not one of {', '.join(KINDS)}")
    if data["kind"] != FINISHED_WORK:
        return False
    if "supersedes" in data:
        raise ValueError(_FINISHED_REPLACES)
    return True


def with_kind_status(entry: str, finished_work: bool) -> str:
    """A rendered log entry; finished work is marked retired under its heading,
    which keeps its text in the log and its row out of the in-force index."""
    if not finished_work:
        return entry
    return re.sub(r"(?m)^(### ADR-\d+:.*)$", r"\1\n- **Status:** deprecated", entry, count=1)
