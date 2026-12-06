"""What ``extend`` asks of the panel unit Tq (campaign dfp-binding, unit G12).

A loop that carries ``Tq`` (created from G12 on) may be extended only when the panel is settled: either ``Tq`` merged, its merge commit is an ancestor of this
worktree's HEAD, and the sealed record ``panel.json`` it left is sound; or ``Tq`` ended without merging (failed, escalated, held) and the gate document said
"panel not run". A merged ``Tq`` without a record, with an unsealed or unsound record, or whose merge this worktree does not hold, is a refusal. A loop
without ``Tq`` (created before G12) is not asked anything. ``panel_pin`` is the merge commit ``extend`` pins under ``loop.lock``, like T0's.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from lib.gate_hold import PANEL_UNIT, _is_merged

__all__ = ["panel_failed", "panel_pin", "panel_problem", "removal_problem"]


def _row(state: dict) -> dict | None:
    return next((u for u in state.get("units") or [] if str(u.get("id")).lower() == PANEL_UNIT.lower()), None)


def panel_failed(unit: dict) -> bool:
    """The panel unit ended without a merge: the gate goes on with "panel not run"."""
    return str(unit.get("id")).lower() == PANEL_UNIT.lower() and not _is_merged(unit) and unit.get("status") in ("failed", "escalated", "held")


def panel_pin(state: dict) -> str | None:
    row = _row(state)
    return None if row is None else row.get("merged_commit")


def removal_problem(units: list[dict], campaign_dir: Path, state: dict) -> str | None:
    """A reason to refuse a unit list that removes tests (``Wt-`` units, G13): a loop created before the binding check or the panel (no stamp, no ``Tq``) is
    never extended with a test removal, whatever the decisions say."""
    if not any(str(u.get("id", "")).lower().startswith("wt-") for u in units):
        return None
    if not (campaign_dir / "binding_version.json").is_file() or not (campaign_dir / "panel_version.json").is_file() or _row(state) is None:
        return "this campaign was created before the binding check and the panel (no version stamp or no Tq unit): it is never extended with a test removal"
    return None


def panel_problem(state: dict, repo_root: Path, t0: Path) -> str | None:
    """A reason ``extend`` must refuse (or ``None``): see the module text."""
    row = _row(state)
    if row is None:
        return None
    if panel_failed(row):   # "panel not run": a record lying around is not the panel's result, and removals key on a merged Tq
        from lib.conversion_panel_record import PANEL_FILE as _file   # noqa: PLC0415
        return f"the panel unit {PANEL_UNIT} ended without a merge but {t0 / _file} exists: it is not the panel's result; remove it, then extend" if (t0 / _file).is_file() else None
    if not row.get("merged_commit"):
        return f"the panel unit {PANEL_UNIT} is not merged (a unit held for a merge timeout is reconciled first)"
    try:
        r = subprocess.run(["git", "-C", str(repo_root), "merge-base", "--is-ancestor", str(row["merged_commit"]), "HEAD"], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return "git did not answer in time while checking the panel unit's merge"
    if r.returncode != 0:
        return f"this worktree does not hold the merge {row['merged_commit']} of {PANEL_UNIT} (sync the campaign worktree to the merged main first; the panel record is read from it)"
    from lib.conversion_panel_record import PANEL_FILE, verify   # noqa: PLC0415 (the shared libs are on sys.path once the tool is loaded)
    path = t0 / PANEL_FILE
    try:
        rec = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return f"{PANEL_UNIT} merged but {path} is missing or unreadable: the panel left no record (a merged panel without a record is refused)"
    try:   # the working tree must be the record Tq merged: a later edit is a refusal, whatever it says
        rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
        merged = subprocess.run(["git", "-C", str(repo_root), "show", f"{row['merged_commit']}:{rel}"], capture_output=True, timeout=30)   # bytes: the record is UTF-8, never the console code page
        merged_rec = json.loads(merged.stdout.decode("utf-8-sig")) if merged.returncode == 0 else None
    except (ValueError, subprocess.TimeoutExpired):   # includes a blob that is not UTF-8 or not JSON
        return f"the panel record {path} cannot be compared with the merge of {PANEL_UNIT}"
    if merged_rec != rec:
        return f"the panel record {path} differs from the one {PANEL_UNIT} merged (edited after the merge, or not part of it)"
    try:
        problems = verify(rec)
    except (AttributeError, TypeError, KeyError):
        problems = ["the record has the wrong shape"]
    if problems:
        return f"the panel record {path} is not sound: " + "; ".join(problems)
    if not rec.get("sealed_at"):
        return f"the panel record {path} is not sealed: the panel did not finish"
    return None
