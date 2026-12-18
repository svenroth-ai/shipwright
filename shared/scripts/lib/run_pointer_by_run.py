"""Per-run copy of the iterate run pointer.

``iterate_active/<session_id>.json`` is last-writer-wins: a second iterate in the
same session replaces it, and every consumer that reads it by session id then
loses the first run. This copy is keyed by run id, so a resolver that knows the
run id (the review salvage hook) still finds the run's worktree.

It lives in a subdirectory on purpose: scans of ``iterate_active/*.json`` (stop
guard, hard-blocker, root-files gates) never see it.

Residual risk, accepted: the copy is itself last-writer-wins on ``session_id``. If
session B resumes run X and session A then starts run Y, A's reviewer for X finds
neither pointer matching and the hook refuses (fails safe: nothing is written).
"""

from __future__ import annotations

import contextlib
import json
from pathlib import Path

from lib.atomic_write import durable_atomic_write
from lib.iterate_entry import sanitize_run_id_for_filename

BY_RUN_DIRNAME = "by_run"


def by_run_dir(main_root: Path) -> Path:
    return main_root / ".shipwright" / "iterate_active" / BY_RUN_DIRNAME


def run_pointer_path(main_root: Path, run_id: str) -> Path:
    return by_run_dir(main_root) / f"{sanitize_run_id_for_filename(run_id)}.json"


def write_by_run_pointer(main_root: Path, run_id: str, pointer: dict) -> Path:
    target = run_pointer_path(main_root, run_id)
    durable_atomic_write(target, json.dumps(pointer, indent=2, ensure_ascii=False) + "\n")
    return target


def retire_by_run_pointer(main_root: Path, run_id: str) -> None:
    """Best effort: a delivered run stops resolving through its per-run copy."""
    if not run_id.strip():
        return
    path = run_pointer_path(main_root, run_id)
    with contextlib.suppress(OSError, ValueError, AttributeError):
        if json.loads(path.read_text(encoding="utf-8")).get("run_id") == run_id:  # sanitising can merge two ids
            path.unlink()
