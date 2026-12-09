#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""PostToolUse hook: nudge + write marker when an edit crosses the size limit.

Per Campaign A.foundation (bloat cleanup): per-filetype limits (300 source/
tests, 400 runtime-prompt — SKILL.md / CLAUDE.md / agents / prompts via
``bloat_baseline.classify_md``; docs skipped). On every crossing / anti-ratchet
event it writes a per-session marker
``<repo-root>/.shipwright/locks/bloat_pending.<session_id>.json`` (root via
``main_repo_root_or``, never cwd); ``bloat_gate_on_stop.py`` reads it (TTL) + blocks on
anti-ratchet entries or new crossings outside the baseline. PostToolUse stays
advisory (always exits 0); only the Stop-Gate blocks.

Crossing detection is stateless: ``Edit`` without ``replace_all`` uses the line
delta; otherwise ``before`` is the line count at ``git HEAD`` (unknown -> nudge).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_SHARED_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from lib import bloat_baseline as _bb  # noqa: E402
from lib.bloat_marker_write import _write_marker_entry  # noqa: E402 -- marker writer (split out)
from lib.repo_root import main_repo_root_or  # noqa: E402
# No resolver fallback (BRIEF 12.8): lib.bloat_baseline needs the resolver anyway and stays strict, because the
# pre-commit anti-ratchet and the CI gate read the baseline through it (a root-name fallback would fail open).
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parents[1] / "lib"); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402

DEFAULT_MAX_LINES = _bb.LIMIT_SOURCE  # 300; runtime-prompts override to 400.


def _read_payload() -> dict:
    try:
        raw = sys.stdin.read()
    except (OSError, ValueError):
        return {}
    if not raw or not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _md_classification(file_path: str) -> str | None:
    """Thin wrapper around :func:`bloat_baseline.classify_md`."""
    return _bb.classify_md(file_path)


def _limit_for(file_path: str, cwd: Path) -> int | None:
    """Limit applicable to ``file_path``; honours the source-limit override.

    Runtime-prompt limit (400) is fixed by the campaign and is NOT
    user-overridable. The legacy ``shipwright_build_config.json::
    enforcement.max_file_lines`` override applies to source files only.
    """
    classification = _md_classification(file_path)
    if classification == "runtime-prompt":
        return _bb.LIMIT_RUNTIME_PROMPT
    if classification == "doc":
        return None
    base = _bb.limit_for(file_path)
    if base is None:
        return None
    try: config = _sp.path("build_config", cwd)
    except _sp.LayoutError as exc: exc.say("file-size"); return base  # two copies: the default limit, said aloud (R1e-2)
    if not config.is_file(): return base
    try:
        data = json.loads(config.read_text(encoding="utf-8"))
        return int(data.get("enforcement", {}).get("max_file_lines", base))
    except (json.JSONDecodeError, OSError, AttributeError, TypeError, ValueError):
        return base


def _should_skip(file_path: str) -> bool:
    return _bb.should_skip(file_path)


def _file_newlines(path: Path) -> int:
    try:
        with path.open("rb") as fh:
            return fh.read().count(b"\n")
    except OSError:
        return 0


def _git_head_newlines(path: Path) -> int | None:
    try:
        top = subprocess.run(
            ["git", "-C", str(path.parent), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5,
        )
        if top.returncode != 0:
            return None
        repo_root = Path(top.stdout.strip())
        try:
            rel = path.resolve().relative_to(repo_root.resolve())
        except ValueError:
            return None
        blob = subprocess.run(
            ["git", "-C", str(repo_root), "show", f"HEAD:{rel.as_posix()}"],
            capture_output=True, timeout=5,
        )
        if blob.returncode != 0:
            return 0
        return blob.stdout.count(b"\n")
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def _before_newlines(tool_name: str, tool_input: dict, now: int, path: Path) -> int | None:
    if tool_name == "Edit" and not tool_input.get("replace_all"):
        old = tool_input.get("old_string")
        new = tool_input.get("new_string")
        if isinstance(old, str) and isinstance(new, str):
            return now - (new.count("\n") - old.count("\n"))
    return _git_head_newlines(path)


def _emit_nudge(file_path: str, now: int, limit: int) -> None:
    message = (
        f"NOTE - {file_path} just crossed the {limit}-line size guideline "
        f"(now {now} lines). Large source files are harder for AI agents to "
        f"edit reliably -- more context consumed, weaker edit localisation. "
        f"This edit is not blocked, but where the project keeps a bloat "
        f"baseline the Stop hook blocks a new crossing that is not in it. "
        f"Splitting the file, or a baseline entry with an ADR, clears it."
    )
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": message,
        }
    }))


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------

def main() -> int:
    payload = _read_payload()
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return 0
    file_path = tool_input.get("file_path")
    if not isinstance(file_path, str) or not file_path:
        return 0
    path = Path(file_path)
    if not path.is_file():
        return 0
    if _should_skip(file_path):
        return 0
    # Canonical MAIN repo root (fail-soft), never Path.cwd() — see
    # main_repo_root_or: a sub-package cwd must not leak the marker nested.
    root = main_repo_root_or(Path.cwd())
    # Only govern files within THIS project (sibling repo -> skip; advisory).
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return 0
    limit = _limit_for(file_path, root)
    if limit is None:
        return 0
    now = _file_newlines(path)
    if now <= limit:
        return 0
    before = _before_newlines(
        str(payload.get("tool_name") or ""), tool_input, now, path,
    )
    # "newly" crossed vs grew-an-already-oversize file. Marker written either
    # way; the Stop-Gate decides (anti-ratchet always blocks).
    is_crossing = before is None or before <= limit
    try:
        _write_marker_entry(root, file_path, now, limit, before, payload)
    except OSError:
        # Marker write must never break the tool flow.
        pass
    if is_crossing:
        _emit_nudge(file_path, now, limit)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 -- advisory hook: never break the tool flow
        sys.exit(0)
