"""Per-run copy of the iterate run pointer.

``iterate_active/<session_id>.json`` is last-writer-wins: a second iterate in the
same session replaces it, and every consumer that reads it by session id then
loses the first run. This copy is keyed by run id, so a resolver that knows the
run id (the review salvage hook) still finds the run's worktree.

It lives in a subdirectory on purpose: scans of ``iterate_active/*.json`` (stop
guard, hard-blocker, root-files gates) never see it.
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
    with contextlib.suppress(OSError):
        run_pointer_path(main_root, run_id).unlink(missing_ok=True)


def prune_by_run_pointers(main_root: Path) -> int:
    """Delete per-run copies whose worktree no longer exists; never raises."""
    removed = 0
    for pointer in by_run_dir(main_root).glob("*.json"):
        try:
            worktree = Path(json.loads(pointer.read_text(encoding="utf-8")).get("worktree_path", ""))
        except (ValueError, OSError):
            continue
        if not worktree.is_dir():
            with contextlib.suppress(OSError):
                pointer.unlink()
                removed += 1
    return removed
