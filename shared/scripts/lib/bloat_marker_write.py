"""Per-session bloat marker writer for the ``check_file_size.py`` PostToolUse hook.

Split out of ``shared/scripts/hooks/check_file_size.py`` (bloat hygiene) with
behaviour unchanged: the hook imports :func:`_write_marker_entry`, so
``check_file_size._write_marker_entry`` keeps working for existing callers.
Writes ``<main-root>/.shipwright/locks/bloat_pending.<session_id>.json``, which
``bloat_gate_on_stop.py`` reads.
"""

from __future__ import annotations

import datetime
import json
import os
from pathlib import Path

from lib import bloat_baseline as _bb
from lib.atomic_write import durable_atomic_write


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _session_id(payload: object = None) -> str:
    """Marker key: payload ``session_id`` (+ ``agent_id`` suffix when the hook
    fires inside a subagent — see :func:`bloat_baseline.marker_key`), else
    ``SHIPWRIGHT_SESSION_ID`` (unset in this process), else ``"unknown"``."""
    return _bb.marker_key(
        payload if isinstance(payload, dict) else None,
        os.environ.get("SHIPWRIGHT_SESSION_ID"),
    )


def _marker_path(cwd: Path, sid: str) -> Path:
    return cwd / ".shipwright" / "locks" / f"bloat_pending.{sid}.json"


def _load_existing_marker(marker: Path) -> dict:
    if not marker.is_file():
        return {"version": 1, "entries": []}
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "entries": []}
    if not isinstance(data, dict):
        return {"version": 1, "entries": []}
    entries = data.get("entries")
    if not isinstance(entries, list):
        data["entries"] = []
    return data


def _atomic_write_marker(marker: Path, doc: dict) -> None:
    """Durable atomic write (tmp + fsync + os.replace via the shared
    :func:`durable_atomic_write`)."""
    durable_atomic_write(marker, json.dumps(doc, indent=2, sort_keys=False) + "\n")


def _baseline_paths(cwd: Path) -> set[str]:
    doc = _bb.load(cwd)
    if not doc:
        return set()
    return {e["path"] for e in doc.get("entries", []) if isinstance(e, dict)}


def _governing_baseline_paths(main_root: Path, norm_path: str) -> set[str]:
    """Baseline paths governing ``norm_path``: the worktree's own baseline for a
    ``.worktrees/<slug>/`` path (MAIN fallback when absent/empty), else MAIN —
    mirrors the Stop gate's ``_baseline_for`` (trg-537334f1)."""
    wt = _bb.worktree_root_for(main_root, norm_path)
    wt_paths = _baseline_paths(wt) if wt is not None else set()
    return wt_paths or _baseline_paths(main_root)


def _classification_label(file_path: str) -> str:
    md = _bb.classify_md(file_path)
    return md if md == "runtime-prompt" else "source"


def _rel_path(cwd: Path, abs_path: Path) -> str:
    try:
        return _bb.normalize_path(str(abs_path.resolve().relative_to(cwd.resolve())))
    except ValueError:
        return _bb.normalize_path(str(abs_path))


def _write_marker_entry(
    main_root: Path, file_path: str, now: int, limit: int, before: int | None,
    payload: dict,
) -> None:
    """Upsert one entry into the per-session marker file (read-modify-write).
    ``main_root`` is the canonical MAIN repo root (see ``main()``), not cwd."""
    sid = _session_id(payload)
    marker = _marker_path(main_root, sid)
    norm_path = _rel_path(main_root, Path(file_path))
    # trg-305e2aab/trg-537334f1: classify against the GOVERNING baseline (the
    # worktree's own for a `.worktrees/<slug>/` path) so the stored delta matches
    # the tree the Stop gate re-measures; `norm_path` keeps the prefix for that.
    in_allowlist = _bb.strip_worktree_prefix(norm_path) in _governing_baseline_paths(main_root, norm_path)
    delta = "anti-ratchet" if in_allowlist else "crossing"
    entry = {
        "path": norm_path,
        "now": now,
        "limit": limit,
        "classification": _classification_label(file_path),
        "was_in_allowlist": in_allowlist,
        "delta": delta,
        "ts": _now_iso(),
    }
    doc = _load_existing_marker(marker)
    entries = [e for e in doc.get("entries", []) if e.get("path") != norm_path]
    entries.append(entry)
    doc["entries"] = entries
    _atomic_write_marker(marker, doc)
