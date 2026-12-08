"""Which pending decision drop is the one being written again (retry safety).

Split out of ``tools/write_decision_drop.py``, which is its only caller.
"""

from __future__ import annotations

import json
from pathlib import Path

from .atomic_write import durable_atomic_write

# Semantic fields the idempotency key compares on — excludes the volatile
# ``date`` (same-day-stable, but a cross-midnight re-run must still dedup) and
# ``commit`` (empty at F3 time). Two drops with the same run_id AND identical
# values for all of these are the SAME ADR re-written, not a new one.
_DEDUP_KEYS = (
    "run_id", "section", "title", "context", "decision", "consequences",
    "rationale", "rejected", "architecture_impact", "spec_ref", "supersedes",
    "supersedes_none", "kind",
)


def find_existing_drop(dd: Path, safe: str, payload: dict) -> Path | None:
    """Return an existing ``<safe>_NNN.json`` drop whose semantic content equals
    ``payload`` (ignoring volatile date/commit), else ``None``.

    Makes re-invocation idempotent per ``(run_id, content)`` so a whole-bundle
    retry after a partial finalize failure does NOT duplicate the ADR
    (iterate-2026-07-15-finalize-bundle). A drop with the same run_id but
    DIFFERENT content still gets its own counter — the multi-ADR-per-run feature
    is preserved.
    """
    if not dd.is_dir():
        return None
    for existing in sorted(dd.glob(f"{safe}_*.json")):
        try:
            data = json.loads(existing.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        keys = _DEDUP_KEYS
        if "kind" not in data and payload["kind"] == "decision":  # written before the questions: a decision
            keys = tuple(k for k in keys if k not in ("kind", "supersedes_none"))
        if all(data.get(k) == payload.get(k) for k in keys):
            return existing
    return None


def record_answers(existing: Path, payload: dict) -> None:
    """A matching drop from before the questions gets the answers just given; nothing else changes."""
    data = json.loads(existing.read_text(encoding="utf-8"))
    if "kind" in data:
        return
    data.update({k: payload[k] for k in ("kind", "supersedes_none") if k in payload})
    durable_atomic_write(existing, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
