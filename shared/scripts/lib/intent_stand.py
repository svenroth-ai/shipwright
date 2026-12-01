"""The ``Stand vN <hex6>`` line that binds a question and a read page to one state of ``intent.md`` (U2a2).

``<hex6>`` is the first six hex characters of :func:`lib.intent_confirmation.doc_digest` (statuses are not part of it).
``vN`` counts the distinct file states that took part in a confirmation dialog, oldest first: a state the drop
files already know keeps its number, a new one is the next number. So the question builder and the read page
agree without any shared state beyond the (append-only) confirmation records, and the number does not move when
the answer to the question is recorded (the digest is then known, at the same position).

Pure apart from reading the drop files; stdlib only.
"""

from __future__ import annotations

import json
from pathlib import Path

from lib.intent_confirmation import CONFIRM_DIR_REL, doc_digest


def known_digests(project_root: Path | str) -> list[str]:
    """Every distinct ``doc_digest`` in the project's confirmation drop files, ordered by first timestamp."""
    first: dict[str, str] = {}
    directory = Path(project_root) / CONFIRM_DIR_REL
    files = sorted(directory.glob("*.jsonl")) if directory.is_dir() else []
    for path in files:
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            digest = rec.get("doc_digest") if isinstance(rec, dict) else None
            if isinstance(digest, str) and digest:
                ts = str(rec.get("ts") or "")
                if digest not in first or ts < first[digest]:
                    first[digest] = ts
    return [d for d, _ts in sorted(first.items(), key=lambda kv: (kv[1], kv[0]))]


def stand_version(doc: dict, project_root: Path | str) -> int:
    known = known_digests(project_root)
    digest = doc_digest(doc)
    return known.index(digest) + 1 if digest in known else len(known) + 1


def stand_line(doc: dict, project_root: Path | str) -> str:
    """``Stand v3 · 7f3a2c``: the digest is the LAST word, which is where the recorder looks for it."""
    return f"Stand v{stand_version(doc, project_root)} · {doc_digest(doc)[:6]}"


__all__ = ["known_digests", "stand_line", "stand_version"]
