"""Retain the first 3f-bis review range for each unit and reviewed commit."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from .review_record_schema import is_safe_run_id


def freeze_review_range(directory: Path, head: str, base: str, diff_digest: str, *,
                        worktree: Path, run_id: str | None) -> None:
    """Create an immutable assignment before dispatch; refuse a different reentry range."""
    if not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (head, base)):
        raise ValueError("review range requires full Git commit pins")
    target = directory / f"{head}.json"
    if run_id is not None:
        if not is_safe_run_id(run_id):
            raise ValueError("invalid run id for review range recovery")
        candidates = worktree / ".shipwright" / "runs" / run_id / "review-candidates" / head
        if not target.exists() and not target.is_symlink():
            try:
                saved = any(path.name.endswith("_review_reply.json") for path in candidates.iterdir())
            except FileNotFoundError:
                saved = False
            if saved:
                raise ValueError(f"saved reply at {head[:12]} has no bound review range; preserve it without reusing it")
    directory.mkdir(parents=True, exist_ok=True)
    expected = json.dumps({"base_sha": base, "diff_sha256": diff_digest}) + "\n"
    with tempfile.TemporaryDirectory(prefix=".review-range-", dir=directory, ignore_cleanup_errors=True) as scratch:
        staged = Path(scratch) / target.name
        staged.write_text(expected, encoding="utf-8", newline="\n")
        try:
            os.link(staged, target)
        except FileExistsError:
            if target.is_symlink() or target.read_text(encoding="utf-8") != expected:
                raise ValueError(f"review range changed at {head[:12]}; retain its replies under the original range") from None
