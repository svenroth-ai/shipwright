"""Carry out a root-files move plan, and rewrite the ``@`` imports of CLAUDE.md / AGENTS.md (R2).

Counterpart of :mod:`root_files_plan`: the plan decides, this module moves. Per FILE, so an interrupted move
converges when run again; ``git mv`` for tracked files (git sees a rename, the history follows), a rename plus
``git add`` for untracked ones; it never overwrites and never touches a lock, a ``.tmp`` file or the event log.
Order: every other file first (moves, then identical-twin drops, then the derived leftovers), the run config
after them, and the pointer stub last, created exclusively and staged; a stub that cannot be staged is a failure
(the commit would record the root marker as deleted). It changes the working tree and the index only.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from lib import root_files_plan as _plan

import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_pointer as _ptr; _a and _sys.path.remove(_p)  #

IMPORT_FILES = ("CLAUDE.md", "AGENTS.md")
_RUNTIME = ".shipwright/runtime/"   # state files the tool moves but never stages


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=120)


def _tracked(root: Path, rel: str) -> bool:
    return _git(root, "ls-files", "--error-unmatch", "--", rel).returncode == 0


def _remove(root: Path, rel: str, *, keep_file: bool = False) -> str | None:
    """Remove a file (``git rm`` if tracked; *keep_file*: only from the index); an error text or ``None``."""
    if _tracked(root, rel):
        proc = _git(root, "rm", "-q", "-f", *(("--cached",) if keep_file else ()), "--", rel)
        return proc.stderr.strip()[:300] if proc.returncode != 0 else None
    (root / rel).unlink(missing_ok=True)
    return None


def apply(root: Path, p: _plan.Plan, flip_version: str | None) -> dict:
    """Execute *p*; ``{"status", "moved", "dropped", ...}`` (statuses as in ``migrate_root_files``)."""
    root = Path(root)
    run = _plan.stub_rel()
    state: dict[str, list] = {"moved": [], "dropped": [], "not_staged": [], "kept_unstaged": []}

    def stop(status: str, **kw) -> dict:
        return {"status": status, **kw, **{k: v for k, v in state.items() if v}}

    def move(src: str, dst: str) -> dict | None:
        if os.path.lexists(root / dst):   # appeared since the plan: never overwrite
            return stop("collision_midway", files=[dst])
        (root / dst).parent.mkdir(parents=True, exist_ok=True)
        staged = dst not in p.kept_unstaged
        if _tracked(root, src) and not staged:    # runtime state or a private file: never staged at the new place
            if (err := _remove(root, src, keep_file=True)) is not None:
                return stop("git_mv_failed", file=src, error=err)
            shutil.move(str(root / src), str(root / dst))
        elif _tracked(root, src):
            proc = _git(root, "mv", "--", src, dst)
            if proc.returncode != 0:
                return stop("git_mv_failed", file=src, error=proc.stderr.strip()[:300])
        else:
            shutil.move(str(root / src), str(root / dst))
            if staged and _git(root, "add", "--", dst).returncode != 0:
                return stop("git_mv_failed", file=dst, error="the moved file could not be staged (an ignore rule hides it?)")
        if not staged:
            state["kept_unstaged"].append(dst)
        state["moved"].append({"from": src, "to": dst})
        return None

    def drop(src: str, dst: str) -> dict | None:
        if (root / src).read_bytes() != (root / dst).read_bytes():   # changed since the plan: never delete it
            return stop("collision_midway", files=[src])
        if (dst not in p.kept_unstaged and not (src.startswith(_RUNTIME) or dst.startswith(_RUNTIME)) and _tracked(root, src) and not _tracked(root, dst)
                and _git(root, "add", "--", dst).returncode != 0):
            return stop("git_mv_failed", file=dst, error="the surviving copy could not be staged")
        if err := _remove(root, src):
            return stop("git_mv_failed", file=src, error=err)
        state["dropped"].append(src)
        return None

    try:
        for pairs, op in ((p.moves, move), (p.drops, drop)):
            for src, dst in pairs:
                if run not in (src, dst) and (failed := op(src, dst)):
                    return failed
        for rel in p.derived_remove:
            if err := _remove(root, rel):
                return stop("git_mv_failed", file=rel, error=err)
            state["dropped"].append(rel)
        for pairs, op in ((p.moves, move), (p.drops, drop)):
            for src, dst in pairs:
                if run in (src, dst):
                    if p.stub == "will_remove" and op is move and (err := _remove(root, run)):
                        return stop("git_mv_failed", file=run, error=err)
                    if failed := op(src, dst):
                        return failed
        if p.stub == "will_write":
            try:
                with open(root / run, "xb") as fh:
                    fh.write(_ptr.render(flip_version or ""))
            except FileExistsError:
                return stop("collision_midway", files=[run])
            if _git(root, "add", "--", run).returncode != 0:
                return stop("git_mv_failed", file=run, error="the pointer stub could not be staged; is it ignored?")
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        return stop("move_failed", error=str(exc)[:300])
    return stop("migrated")


# ---- @imports ----------------------------------------------------------------
def _pattern(direction: str) -> tuple[re.Pattern, dict[str, str]]:
    """Regex over ``@<path>`` imports of migrated files, and ``{matched path: replacement path}``."""
    table = {old: new for old, new in _plan.basename_map().values()}
    mapping = table if direction == _plan.FORWARD else {new: old for old, new in table.items()}
    alternatives = "|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True))
    return re.compile(rf"(?<![\w/.@-])@(?:\./)?({alternatives})(?![\w-]|\.\w)"), mapping


def imports(root: Path, direction: str = _plan.FORWARD, *, rewrite: bool = False) -> list[dict]:
    """Every ``@`` import of a migrated file in CLAUDE.md / AGENTS.md; with *rewrite*, change them on disk
    (bytes, so line endings and a BOM survive) and stage the file. A file that is not UTF-8 or is a symlink is
    reported as ``{"file", "skipped"}``, never silently passed over."""
    regex, mapping = _pattern(direction)
    found: list[dict] = []
    for name in IMPORT_FILES:
        path = Path(root) / name
        if not path.exists() and not path.is_symlink():
            continue
        if path.is_symlink() or not path.is_file():
            found.append({"file": name, "skipped": "a symlink or not a regular file"})
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            found.append({"file": name, "skipped": "not a plain UTF-8 file"})
            continue
        for number, line in enumerate(text.split("\n"), 1):
            for m in regex.finditer(line):
                found.append({"file": name, "line": number, "from": m.group(1), "to": mapping[m.group(1)]})
        if rewrite and regex.search(text):
            path.write_bytes(regex.sub(lambda m: "@" + mapping[m.group(1)], text).encode("utf-8"))
            if _git(Path(root), "add", "--", name).returncode != 0:
                raise OSError(f"{name} was rewritten but could not be staged")
    return found
