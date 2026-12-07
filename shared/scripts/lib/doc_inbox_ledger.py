"""The committed trace of what a release did with a waiting note: ``decision-drops/routing/decided.jsonl``.

The note file and its routing record are removed once an answer is applied, so without this nothing in the release
commit would say that a note was deleted or became a rule, or who decided. One line per applied note: its file name,
the answer, who answered, the reviewers' votes and the SHA-256 of the note line. Never the note text (git history has
the note). The release commits the ``decision-drops/`` folder, so the line travels with the change it explains.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .atomic_write import durable_atomic_write
from .doc_bullets import Bullet, routing_dir

__all__ = ["LEDGER_NAME", "record_applied"]

LEDGER_NAME = "decided.jsonl"  # not *.json: the routing sweep and every record reader pass it by


def record_applied(project_root: Path | str, bullet: Bullet, record: dict) -> None:
    """Append this note's line once (a re-run after a crash adds nothing). Raises ``OSError`` when it cannot."""
    panel = record.get("panel") if isinstance(record.get("panel"), dict) else {}
    entry = {"file": bullet.path.name, "answer": record["answer"], "answered_by": record.get("answered_by") or "unknown",
             "votes": panel.get("voices") or {}, "text_sha256": hashlib.sha256(bullet.text.encode("utf-8")).hexdigest()}
    line = json.dumps(entry, sort_keys=True, ensure_ascii=True).encode("ascii")
    path = routing_dir(project_root) / LEDGER_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_bytes() if path.exists() else b""
    if line in old.splitlines():
        return
    gap = b"" if not old or old.endswith(b"\n") else b"\n"
    durable_atomic_write(path, old + gap + line + b"\n")
