"""Copy the evidence blocks of a run's ``iterate_latest`` into an F5c entry (``append_iterate_entry --blocks-from-results``)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from lib import shipwright_paths as _sp
from lib.shipwright_layout import LayoutError

__all__ = ["merge_results_blocks"]


def merge_results_blocks(project_root: Path, run_id: str, extra: dict[str, Any]) -> str | None:
    """Copy the evidence blocks of this run's ``iterate_latest`` into ``extra``.

    Returns an error text, or ``None``. The blocks are never typed twice: an
    ``--entry-json`` that already carries one is refused.
    """
    keys = ("test_completeness", "surface_verification")
    clash = [k for k in keys if k in extra]
    if clash:
        return f"--blocks-from-results: --entry-json must not carry {', '.join(clash)}"
    try:
        path = _sp.path("test_results", project_root)
        latest = json.loads(path.read_text(encoding="utf-8-sig")).get("iterate_latest")
    except (LayoutError, OSError, ValueError, AttributeError) as exc:
        return f"--blocks-from-results: the test-results record is missing or unreadable ({exc}); run build_test_results.py"
    if not isinstance(latest, dict) or latest.get("run_id") != run_id:
        return f"--blocks-from-results: iterate_latest does not name {run_id}"
    if not isinstance(latest.get("test_completeness"), dict):
        return "--blocks-from-results: iterate_latest has no test_completeness block"
    for key in keys:
        if isinstance(latest.get(key), dict):
            extra[key] = latest[key]
    return None
