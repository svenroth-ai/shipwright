"""MAINTAINER TOOL (not shipped): turn a Windows-flavoured test command into the WSL one.

Past iterates ran ``npm.cmd --prefix client run test:e2e:chromium -- client/e2e/x.spec.ts`` (backslashes) or put the Windows
worktree path into an argument (``--reporter=list,json C:/dev/repo/.worktrees/x/out.json``). In WSL the same
command must say ``npm``, use forward slashes and point into the Linux worktree.
"""
from __future__ import annotations

import re

_PATHLIKE = re.compile(r"[\w@.:/\\=,+-]+")  # no spaces or shell/regex specials: safe to flip the slashes
_WIN_SHIM = re.compile(r"(?i)\.(cmd|bat|exe)$")


def translate_cmd(args: list[str], win_root: str, wsl_root: str) -> list[str]:
    """``win_root``/``wsl_root``: the Windows worktree and the Linux worktree of THIS run (absolute)."""
    win_fwd = win_root.replace("\\", "/").rstrip("/")
    out: list[str] = []
    for i, arg in enumerate(args):
        a = arg
        if _PATHLIKE.fullmatch(a):
            a = a.replace("\\", "/")
        a = a.replace(win_fwd, wsl_root)
        if i == 0 or _is_cmd_position(args, i):
            a = _WIN_SHIM.sub("", a)
        out.append(a)
    return out


def _is_cmd_position(args: list[str], i: int) -> bool:
    return args[i - 1] in {"&&", "||", ";", "|"}
