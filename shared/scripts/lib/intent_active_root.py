"""Which working tree a recorded confirmation belongs to (intent pyramid, U2b).

The confirmation hook fires in the session whose cwd is NOT always the tree the iterate builds in: an orchestrator
asks the operator from the campaign worktree while the run it asks about lives in a per-unit worktree. The record must
land in the tree the question was ABOUT (that is where F11 reads it), so the hook asks the run pointer
``<main_root>/.shipwright/iterate_active/<session_id>.json`` for the run's worktree and picks, between that tree and the
cwd's tree, the one whose ``intent.md`` carries the ``Stand`` digest the dialog showed.

Trust: the pointer must name this session in its own payload, and its ``worktree_path`` must be a linked worktree of
``main_root`` under ``<main_root>/.worktrees`` (``phase_quality._worktree_identity``: gitdir back-link, no git process).
A pointer that is PRESENT but fails this records NOTHING (``None``) instead of falling back to the cwd tree: a silent
fallback is the bug this module fixes. No pointer, or no session id, keeps the cwd tree as before U2b. Never raises.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from lib.intent_confirmation import short_digest
from lib.intent_parser import parse_intent
from lib.iterate_entry import sanitize_run_id_for_filename
from lib.phase_quality._worktree_identity import is_worktree_of, pointer_owned_by_session

_POINTER_DIR = ".shipwright/iterate_active"
_WORKTREES = ".worktrees"
_STAND_RE = re.compile(r"(?im)^\s*Stand\b[^\n]*?\b([0-9a-f]{6})\s*$")


def _pointer(main_root: Path, session_id: str) -> dict | None:
    """The session's run pointer, under the same file name ``worktree_isolation.write_run_pointer`` gives it."""
    name = sanitize_run_id_for_filename(session_id)
    try:
        data = json.loads((main_root / _POINTER_DIR / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _shown_digests(tool_input: dict) -> set[str]:
    """Every ``Stand`` digest in the question text and the previews of the question(s)."""
    found: set[str] = set()
    for q in tool_input.get("questions") or []:
        if not isinstance(q, dict):
            continue
        texts = [q.get("question"), q.get("preview")] + [o.get("preview") for o in q.get("options") or [] if isinstance(o, dict)]
        for t in texts:
            if isinstance(t, str):
                found.update(m.group(1) for m in _STAND_RE.finditer(t))
    return found


def _digest_of(root: Path, intent_rel: str) -> str | None:
    try:
        return short_digest(parse_intent((root / intent_rel).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def active_root(cwd_root: Path, session_id: str, intent_rel: str, tool_input: dict | None = None,
                main_root: Path | None = None) -> Path | None:
    """The tree to record into: the pointed worktree or ``cwd_root`` (whichever shows the digest the dialog carried), ``None`` for a broken pointer.

    ``main_root`` defaults to the first ancestor of ``cwd_root`` that holds ``.shipwright/iterate_active`` (the main checkout).
    With no digest to compare (or no match) the pointed tree wins over the cwd tree, as the run pointer is the better answer.
    """
    try:
        if not session_id:
            return cwd_root
        if main_root is None:
            main_root = next((p for p in (cwd_root, *cwd_root.parents) if (p / _POINTER_DIR).is_dir()), None)
        if main_root is None:
            return cwd_root
        pointer = _pointer(main_root, session_id)
        if pointer is None:
            return cwd_root
        main_root = main_root.resolve()
        raw = pointer.get("worktree_path")
        if not pointer_owned_by_session(pointer, session_id) or not isinstance(raw, str) or not raw:
            return None
        wt = Path(raw).resolve()
        if (main_root / _WORKTREES) not in wt.parents or not is_worktree_of(wt, main_root):
            return None
        candidates = [r for r in dict.fromkeys([wt, cwd_root.resolve()]) if (r / intent_rel).is_file()]
        if not candidates:
            return cwd_root
        shown = _shown_digests(tool_input or {})
        for root in candidates:
            if _digest_of(root, intent_rel) in shown:
                return root
        return candidates[0]
    except (OSError, ValueError):
        return None
