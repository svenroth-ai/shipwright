"""Which working tree a recorded confirmation belongs to (intent pyramid, U2b).

The confirmation hook fires in the session whose cwd is NOT always the tree the iterate builds in: an orchestrator
asks the operator from the campaign worktree while the run it asks about lives in a per-unit worktree. The record must
land in the tree the question was ABOUT (that is where F11 reads it), so the hook asks the run pointer
``<main_root>/.shipwright/iterate_active/<session_id>.json`` for the run's worktree and records there, always: the pointer
is authoritative. A dialog that showed another tree's text is not rerouted to that tree (the answer would vanish from the
tree F11 reads); the verifier marks its digest as not matching and the record stays unverified.

Trust: the pointer must name this session in its own payload, and its ``worktree_path`` must be a linked worktree of
``main_root`` (``phase_quality._worktree_identity``: gitdir back-link, no git process).
A pointer that is PRESENT but fails this records NOTHING (``None``) instead of falling back to the cwd tree: a silent
fallback is the bug this module fixes. No pointer, or no session id, keeps the cwd tree as before U2b. Never raises.
"""

from __future__ import annotations

import json
from pathlib import Path

from lib.iterate_entry import entry_file_for, sanitize_run_id_for_filename
from lib import repo_root
from lib.phase_quality._run_id_wave import _in_wave_but_identity_unverifiable, _pointer_targets_a_different_wave_unit
from lib.phase_quality._worktree_identity import fast_main_root, is_worktree_of, pointer_owned_by_session

_POINTER_DIR = ".shipwright/iterate_active"


def _pointer(main_root: Path, session_id: str) -> dict | None:
    """The session's run pointer, under the same file name ``worktree_isolation.write_run_pointer`` gives it."""
    name = sanitize_run_id_for_filename(session_id)
    try:
        data = json.loads((main_root / _POINTER_DIR / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _main_root(cwd_root: Path) -> Path | None:
    """The main checkout without a git process: ``.git`` a directory (main itself), or a linked worktree's ``.git`` file
    (``gitdir: <main>/.git/worktrees/<name>``); anything else asks git (``repo_root``)."""
    main = fast_main_root(cwd_root)
    if main is not None:
        return main
    try:
        link = (cwd_root / ".git").read_text(encoding="utf-8").strip()
        if link.startswith("gitdir:"):
            admin = Path(link[len("gitdir:"):].strip())
            admin = (admin if admin.is_absolute() else cwd_root / admin).resolve()      # a relative link is relative to the worktree
            if admin.parent.name == "worktrees" and admin.parent.parent.name == ".git":
                return admin.parent.parent.parent.resolve()
    except (OSError, ValueError):
        pass
    resolved = repo_root.resolve_main_repo_root(cwd_root)
    return resolved.resolve() if resolved is not None else None


def resolve_active_root(cwd_root: Path, session_id: str, main_root: Path | None = None) -> tuple[Path | None, str]:
    """``(tree to record into, reason)``: the run pointer's worktree, ``cwd_root`` without a (usable) pointer, ``None`` plus a
    named reason for a refused one.

    The main checkout is found through the gitdir chain (like ``phase_quality.pointer_worktree_root``), and a linked worktree
    is accepted on its identity alone. The validated pointer decides even when the dialog showed another tree's text: the
    answer is about the running change, and the verifier marks a digest that does not match that tree as unverified, in the
    tree F11 reads. Campaign waves: every unit of a wave shares one session and one pointer file, last writer wins, so a pointer
    naming a SIBLING unit never redirects a unit's own answer (it records in the unit's own tree), and a wave caller that cannot
    prove which unit it is records nothing (same policy as ``pointer_worktree_root``, code review round 1).

    U2b-2 names every refusal. A pointer that names the main checkout is refused (a run lives in its own linked worktree, and a
    record in main would be read by every other run). A pointer LEFT after its run finished (the worktree holds the run's
    iterate entry, F5c) is refused too: F11 retires the pointer at delivery, so one that survives is stale and a late dialog
    must not write into a closed run; limit: a confirmation asked again after F5c in the same run is refused as well, the run
    is resumed with a fresh pointer. The pointer-owner check (the payload must name this session) was already in place.
    """
    try:
        if not session_id:
            return cwd_root, "no session id"
        main_root = main_root or _main_root(cwd_root)
        if main_root is None:
            return cwd_root, "no main checkout found"
        pointer = _pointer(main_root, session_id)
        if pointer is None:
            return cwd_root, "no run pointer"
        raw = pointer.get("worktree_path")
        if not pointer_owned_by_session(pointer, session_id) or not isinstance(raw, str) or not raw:
            return None, "the run pointer of this session is broken (it names another session or has no worktree path)"
        wt = Path(raw)
        wt = (wt if wt.is_absolute() else main_root / wt).resolve()      # a relative path is relative to the main checkout
        if _pointer_targets_a_different_wave_unit(str(wt), cwd_root):
            return cwd_root.resolve(), "a sibling unit's pointer"         # a sibling's pointer, valid or stale, never redirects a unit's own answer
        if wt == main_root.resolve():
            return None, "the run pointer names the main checkout, not a run's worktree"
        if not wt.is_dir() or not is_worktree_of(wt, main_root.resolve()):
            return None, "the run pointer names a directory that is not a linked worktree of this repository (gone or foreign)"
        if _in_wave_but_identity_unverifiable(cwd_root):
            return None, "the run pointer of this session cannot be tied to this unit of the wave"
        run_id = pointer.get("run_id")
        if isinstance(run_id, str) and run_id.strip() and entry_file_for(wt, run_id.strip()).is_file():
            return None, f"the run pointer is left over from a finished run ({run_id.strip()} has its iterate entry)"
        return wt, "run pointer"
    except (OSError, ValueError):
        return None, "the run pointer could not be read"


def active_root(cwd_root: Path, session_id: str, main_root: Path | None = None) -> Path | None:
    """The tree to record into, or ``None`` when the pointer is refused (see :func:`resolve_active_root` for the reason)."""
    return resolve_active_root(cwd_root, session_id, main_root)[0]
