"""The conditions of a real root-files move (R2): version, ignore rules, operator statement, quiet repo.

``gates(...)`` returns ``{gate: {"ok", "detail"}}``; the caller refuses a real run when any is not ok and lists them
in the dry run. The version that counts is the one of the ``shipwright-run`` plugin (it owns the run config the stub
replaces): read from the checkout the tool sits in, else from the newest cached copy under ``~/.claude/plugins``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_pointer as _ptr; _a and _sys.path.remove(_p)  #

_CORE = re.compile(r"(\d+)\.(\d+)\.(\d+)", re.ASCII)
_PLUGIN = "shipwright-run"
#: The release whose writers target ``.shipwright/config/``. ``None`` until R3 sets it: a real run (either
#: direction) is refused while it is ``None``, so the tool cannot be run for real before the flip exists.
FLIP_RELEASE: str | None = "0.38.0"


def _read_version(manifest: Path) -> str | None:
    try:
        version = json.loads(manifest.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        return None
    return version if isinstance(version, str) else None


def triple(version: str | None, *, release_only: bool = False) -> tuple[int, int, int] | None:
    """``(major, minor, patch)``; with *release_only* a pre-release or build suffix is no version at all."""
    m = (_CORE.fullmatch if release_only else _CORE.match)(version or "")
    return tuple(int(g) for g in m.groups()) if m else None


def installed_plugin_version() -> str | None:
    """Version of the ``shipwright-run`` plugin: this checkout's ``plugins/``, else the newest cached copy."""
    for parent in Path(__file__).resolve().parents:
        manifest = parent / "plugins" / _PLUGIN / ".claude-plugin" / "plugin.json"
        if manifest.is_file():
            return _read_version(manifest)
    cache = Path(os.path.expanduser("~")) / ".claude" / "plugins" / "cache" / "shipwright" / _PLUGIN
    found = []
    try:
        for d in cache.iterdir():
            v = _read_version(d / ".claude-plugin" / "plugin.json")
            if triple(v, release_only=True):
                found.append((triple(v, release_only=True), v))
    except OSError:
        return None
    return max(found)[1] if found else None


def _active_run(root: Path) -> str | None:
    pointers = sorted((root / ".shipwright" / "iterate_active").glob("*.json"))
    if pointers:
        return f"an iterate run is active ({pointers[0].name})"
    try:
        listing = subprocess.run(["git", "-C", str(root), "worktree", "list", "--porcelain"], capture_output=True,
                                 text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "git could not list the worktrees"
    if listing.returncode != 0:
        return "git could not list the worktrees"
    if sum(1 for line in listing.stdout.splitlines() if line.startswith("worktree ")) > 1:
        return "another worktree is open (a stale one: git worktree prune)"
    return None


def gates(root: Path, plan, *, flip_version: str | None, gate_confirmed: bool, plugin_downgraded: bool) -> dict:
    """Gate results for *plan* (a ``root_files_plan.Plan``); see the module docstring."""
    from lib import config_gitignore  # noqa: PLC0415 - imported lazily (it spawns git)
    out: dict[str, dict] = {}
    forward = plan.direction == "forward"
    out["flip_release_known"] = {"ok": FLIP_RELEASE is not None, "detail": "R3 has not set FLIP_RELEASE: this tool can only dry-run before the flip release exists" if FLIP_RELEASE is None else f"flip release {FLIP_RELEASE}"}
    flip_version = flip_version or FLIP_RELEASE
    valid = None
    if flip_version and FLIP_RELEASE is not None and flip_version != FLIP_RELEASE:
        flip_version = None     # a typed version must be the real flip release
    if flip_version:
        try:
            _ptr.render(flip_version)
            valid = triple(flip_version, release_only=True)
        except ValueError:
            valid = None
    out["flip_version"] = {"ok": valid is not None, "detail": flip_version if valid else
                           f"--flip-version must be the flip release ({FLIP_RELEASE or 'not set yet'})"}
    shown = installed_plugin_version()
    have = triple(shown, release_only=True)
    if forward:
        ok, detail = bool(valid and have and have >= valid), "the shipwright-run plugin must be at or past the flip version"
    else:
        ok = bool(plugin_downgraded or (have and valid and have < valid))
        detail = "downgrade the plugins below the flip version first, then pass --plugin-downgraded"
    out["plugin_version"] = {"ok": ok, "detail": f"{_PLUGIN} {shown} (read from this tool's own checkout or the newest cached copy)" if ok else f"{detail} (found {shown})"}
    if forward:
        try:
            text = (root / ".gitignore").read_text(encoding="utf-8")
        except OSError:
            text = ""
        hidden = config_gitignore.ignored_by(text, tuple(plan.probe_rels), root) if plan.probe_rels else {}
        out["ignore_rules"] = {"ok": hidden == {}, "detail": "git could not answer the ignore probe" if hidden is None
                               else (f"ignored by the rules: {sorted(hidden)}" if hidden else "no new path is ignored")}
    out["gate_confirmed"] = {"ok": gate_confirmed, "detail": "confirmed" if gate_confirmed else
                             "pass --gate-confirmed once readers and writers are on the dual-read version, writes "
                             "(and any dev server) are stopped"}
    busy = _active_run(root)
    out["quiet"] = {"ok": busy is None, "detail": busy or "no iterate run or second worktree"}
    return out
