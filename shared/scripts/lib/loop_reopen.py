"""Reopen a stopped campaign loop after a person has resolved the stop.

A STRICT-STOP parks every unit that never started (``held`` /
``swept_never_started``) and marks the loop ``finalized``, after which
``next-batch`` never claims again. Only the two operator commands call this.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from lib.campaign_unit_worktree import resolved_worktree_path
from lib.file_lock import file_lock
from lib.loop_state import find_unit_row, now_iso


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                          encoding="utf-8", timeout=60)


def old_unit_checkout(main_root: Path, worktree: Path, row: dict) -> tuple[Path, str] | None:
    """The stopped attempt's worktree and branch, which would block a retry.

    ``None`` when there is none. Raises ``ValueError`` when it holds work, which
    is never removed here.
    """
    slug = worktree.name.removeprefix("campaign-")
    path = resolved_worktree_path(main_root, slug, row["id"], attempt=row.get("attempt") or 0)
    if not path.exists():
        return None
    head = _git(worktree, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").stdout.strip() or "origin/main"
    branch = _git(path, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    status, ahead = _git(path, "status", "--porcelain"), _git(path, "rev-list", "--count", f"{head}..HEAD")
    if status.returncode or ahead.returncode or status.stdout.strip() or ahead.stdout.strip() != "0":
        raise ValueError(f"{path} holds uncommitted or committed work; save or remove it yourself first")
    return path, branch


def remove_checkout(worktree: Path, checkout: tuple[Path, str]) -> None:
    path, branch = checkout
    done = _git(worktree, "worktree", "remove", str(path))
    if done.returncode:
        raise ValueError(f"cannot remove {path}: {done.stderr.strip()}")
    if branch and branch != "HEAD":
        if _git(worktree, "branch", "-D", branch).returncode:  # no commits of its own, checked above
            print(f"warning: delete the branch {branch} yourself before the unit runs again", file=sys.stderr)


def require_unbuilt(state: dict, unit: str) -> dict:
    """The row of a stopped unit that was never built; only such a unit may run again."""
    row = find_unit_row(state, unit)
    if row is None or row.get("commit") or not (
            row["status"] in ("failed", "pending")
            or (row["status"] == "held" and row.get("reason_code") == "swept_never_started")):
        raise ValueError(f"unit {unit} is not a stopped, unbuilt unit of this campaign")
    return row


def require_stopped(state: dict, target: str | None) -> None:
    """A drain still running would sweep whatever is reopened straight back."""
    busy = [u["id"] for u in state["units"]
            if u["status"] in ("claimed", "running", "merging") and u["id"] != target]
    if busy:
        raise ValueError(f"the campaign is still working on {', '.join(busy)}; wait until it has stopped")


def read_loop(worktree: Path) -> dict:
    return json.loads((worktree / ".shipwright" / "loop_state.json").read_text(encoding="utf-8"))


def still_stopped(worktree: Path) -> str:
    """One line per unit that no re-run will pick up by itself; empty when there is none."""
    return "".join(f"\n  not requeued: {u['id']} is {u['status']} ({u.get('reason_code') or 'no reason recorded'}); "
                   "if its pull request is merged, record it with mark_unit_merged_by_operator.py"
                   for u in read_loop(worktree)["units"] if u["status"] in ("held", "failed"))


def reopen(worktree: Path, operator: str, reason: str, *, requeue: str | None = None) -> list[str]:
    """Clear ``finalized`` and set never-started units, plus ``requeue``, back to ``pending``."""
    state_path = worktree / ".shipwright" / "loop_state.json"
    with file_lock(state_path.parent / "loop.lock", timeout_seconds=30):
        state = json.loads(state_path.read_text(encoding="utf-8"))
        # checked again here: the state may have moved while the person was typing
        target = require_unbuilt(state, requeue) if requeue else None
        require_stopped(state, target["id"] if target else None)
        rows = [u for u in state["units"]
                if u is target or (u["status"] == "held" and u.get("reason_code") == "swept_never_started")]
        for row in rows:
            was = {key: value for key in ("reason_code", "failure_reason", "finished_at", "result_path")
                   if (value := row.pop(key, None))}
            row.setdefault("mark_audit", []).append(
                {"at": now_iso(), "from": row["status"], "to": "pending", "reason": reason, "operator": operator,
                 "was": was})
            row["status"] = "pending"
        state.pop("finalized", None)
        state.setdefault("reopen_audit", []).append({"at": now_iso(), "operator": operator, "reason": reason})
        tmp = state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(state_path)
    return [row["id"] for row in rows]
