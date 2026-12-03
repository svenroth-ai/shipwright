"""What a root-files move would do, decided read-only (campaign ``root-files-into-config``, R2).

``plan(root, direction)`` answers, per registry file, one of: move, drop the identical twin, already moved,
absent, or refuse. It never writes; :mod:`root_files_apply` does the work and :mod:`root_files_gates` says which
of the operator's conditions are missing. The rules are BRIEF 4.1, 4.6, 4.7 (3, 4) and 14:

* only registry names are ever matched, so a lock, a ``.tmp`` file or the event log can never be moved;
* a derived file (``test_results``) is not migrated as content: the old-side copy is removed, it is regenerated;
  a retired one is left alone;
* the run config is the one file with a stub: forward it moves last and the root keeps a pointer stub;
  a stub of any kind at the new place, an edited or too-new stub at the root, or a root stub without the new copy
  is refused, never read as config or as empty;
* both places holding different bytes, a symlink (also a symlinked config folder), or a directory in the way is a refusal;
* an untracked root file the project ignores is moved but not staged (``kept_unstaged``).
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp, shipwright_pointer as _ptr; _a and _sys.path.remove(_p)  #

FORWARD = "forward"
REVERSE = "reverse"
RUN_KEY = "run_config"
_FOLDERS = (".shipwright", ".shipwright/config", ".shipwright/runtime")


@dataclass
class Plan:
    direction: str
    moves: list[tuple[str, str]] = field(default_factory=list)       # (from, to), repo-relative POSIX
    drops: list[tuple[str, str]] = field(default_factory=list)       # (twin to drop, surviving copy)
    already: list[str] = field(default_factory=list)                 # keys found only at their destination
    collisions: list[str] = field(default_factory=list)              # destination paths holding other bytes
    refusals: list[dict] = field(default_factory=list)               # {"reason", "path", "fix"}
    derived_skipped: list[str] = field(default_factory=list)         # derived files the tool does not migrate
    derived_remove: list[str] = field(default_factory=list)          # their old-side copies, removed
    retired_skipped: list[str] = field(default_factory=list)
    kept_unstaged: list[str] = field(default_factory=list)           # untracked + ignored at the source: not staged
    stub: str = "none"       # forward: will_write | present | none; reverse: will_remove | none
    probe_rels: list[str] = field(default_factory=list)              # paths the ignore probe must find trackable

    @property
    def has_work(self) -> bool:
        return bool(self.moves or self.drops or self.derived_remove or self.stub in ("will_write", "will_remove"))


def movable_keys() -> list[str]:
    """Registry rows the tool migrates, run config LAST (BRIEF 8.3)."""
    keys = [s.key for s in _sp.SPECS.values() if s.moves and not s.retired and s.kind != _sp.DERIVED]
    return [k for k in keys if k != RUN_KEY] + ([RUN_KEY] if RUN_KEY in keys else [])


def stub_rel() -> str:
    """Repo-relative path of the root run config, where the pointer stub sits."""
    return _sp.known_rels(RUN_KEY)[-1]


def _old_new(key: str) -> tuple[str, str]:
    """``(legacy, new)`` repo-relative paths of a row that moves (``known_rels`` lists new first)."""
    rels = _sp.known_rels(key)
    return rels[-1], rels[0]


def basename_map() -> dict[str, tuple[str, str]]:
    """``{basename: (old repo-relative, new repo-relative)}`` for every migrated row (the imports use it)."""
    out = {}
    for key in movable_keys():
        out[_sp.spec(key).basename] = _old_new(key)
    return out


def _git_ok(root: Path, *args: str) -> bool:
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _git_out(root: Path, *args: str) -> str:
    try:
        proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return "?"
    return proc.stdout.strip() if proc.returncode == 0 else "?"


def _same_bytes(a: Path, b: Path) -> bool:
    try:
        return a.read_bytes() == b.read_bytes()
    except OSError:
        return False


def _stub_kind(path: Path) -> str | None:
    """The pointer verdict of a file's bytes (``None``: unreadable); ``not_stub`` for ordinary config."""
    try:
        return _ptr.classify(path.read_bytes()).kind
    except OSError:
        return None


def _kind(path: Path) -> str:
    if path.is_symlink():
        return "symlink"
    if path.is_file():
        return "file"
    return "absent" if not path.exists() else "other"


def plan(root: Path, direction: str = FORWARD) -> Plan:
    """The move plan for *root* (see the module docstring)."""
    root = Path(root)
    p = Plan(direction)
    for folder in _FOLDERS:
        if (root / folder).is_symlink():
            p.refusals.append({"reason": "unexpected_entry", "path": folder,
                               "fix": "the target folder is a symlink; replace it with a real folder"})
    for s in _sp.SPECS.values():
        if s.retired and any((root / r).exists() for r in _sp.known_rels(s.key)):
            p.retired_skipped.append(s.basename)
        if s.moves and not s.retired and s.kind == _sp.DERIVED:
            old, new = _old_new(s.key)
            side = old if direction == FORWARD else new
            if (root / side).exists() or (root / side).is_symlink():
                p.derived_skipped.append(s.basename)
                p.derived_remove.append(side)
    for key in movable_keys():
        old, new = _old_new(key)
        src, dst = (old, new) if direction == FORWARD else (new, old)
        s_path, d_path = root / src, root / dst
        sk, dk = _kind(s_path), _kind(d_path)
        if "symlink" in (sk, dk) or "other" in (sk, dk):
            bad = src if sk in ("symlink", "other") else dst
            p.refusals.append({"reason": "unexpected_entry", "path": bad,
                               "fix": "a symlink or a directory sits where a Shipwright file belongs; resolve it by hand"})
            continue
        if key == RUN_KEY and _run_config_special(root, p, direction, src, dst, sk, dk):
            continue
        if sk == "absent":
            if dk == "file":
                p.already.append(key)
            continue
        if dk == "absent":
            p.moves.append((src, dst))
            if ".shipwright/runtime/" in (src[:20], dst[:20]):
                p.kept_unstaged.append(dst)       # runtime state is never committed
            elif not _git_ok(root, "ls-files", "--error-unmatch", "--", src) and _git_ok(root, "check-ignore", "-q", "--", src):
                p.kept_unstaged.append(dst)
        elif _same_bytes(s_path, d_path):
            if _git_ok(root, "ls-files", "--error-unmatch", "--", src) and _git_out(root, "status", "--porcelain", "--", src):
                p.refusals.append({"reason": "uncommitted_change", "path": src,
                                   "fix": "this tracked file has uncommitted changes: commit or restore it, then run again"})
                continue
            p.drops.append((src, dst))
        else:
            p.collisions.append(dst)
            continue
        if direction == FORWARD and dst.startswith(".shipwright/config/") and dst not in p.kept_unstaged:
            p.probe_rels.append(dst)       # a file the project keeps out of git is not asked to be trackable
    if direction == FORWARD and RUN_KEY in movable_keys():
        old, new = _old_new(RUN_KEY)
        if _stub_kind(root / old) == _ptr.STUB:
            p.stub = "present"
        elif any(s == old for s, _ in (*p.moves, *p.drops)) or (_kind(root / old) == "absent" and _kind(root / new) == "file"):
            p.stub = "will_write"
            p.probe_rels.append(old)
    return p


def _run_config_special(root: Path, p: Plan, direction: str, src: str, dst: str, sk: str, dk: str) -> bool:
    """The stub rules (BRIEF 14.1/14.3/14.5); True when the key is fully handled here."""
    old = src if direction == FORWARD else dst
    new = dst if direction == FORWARD else src
    root_kind, new_kind = (sk, dk) if direction == FORWARD else (dk, sk)
    rk = _stub_kind(root / old) if root_kind == "file" else None
    nk = _stub_kind(root / new) if new_kind == "file" else None
    if nk in (_ptr.STUB, _ptr.TOO_NEW, _ptr.EDITED):
        p.refusals.append({"reason": "stub_at_new_path", "path": new,
                           "fix": f"{new} is a pointer stub, never config: restore the real run config there; nothing was changed"})
        return True
    if rk in (_ptr.TOO_NEW, _ptr.EDITED):
        p.refusals.append({"reason": "pointer_not_plain", "path": old,
                           "fix": f"{old} is a pointer stub of a newer or edited format: update the plugins or restore the "
                                  f"stub; nothing was changed"})
        return True
    if rk == _ptr.STUB and new_kind == "absent":
        p.refusals.append({"reason": "incomplete_migration", "path": new,
                           "fix": f"the root file is a pointer stub but {new} is missing: restore it from git history "
                                  f"or from a backup; nothing was changed"})
        return True
    if rk == _ptr.STUB:    # stub + new copy: migrated
        if direction == FORWARD:
            p.already.append(RUN_KEY)
        else:
            p.stub = "will_remove"
            p.moves.append((new, old))
        return True
    if direction == REVERSE and root_kind == "file" and new_kind == "file":
        p.refusals.append({"reason": "stub_overwritten", "path": old,
                           "fix": "the root run config is not the stub any more: keep it for inspection, the copy at the "
                                  "new place is the source of truth; nothing was changed"})
        return True
    return False
