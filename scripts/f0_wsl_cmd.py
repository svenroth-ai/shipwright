"""MAINTAINER TOOL (not shipped): turn a Windows-flavoured test command into the WSL one.

Past iterates ran ``npm.cmd --prefix client run test:e2e:chromium -- client/e2e/x.spec.ts`` with backslashes,
or put the Windows worktree path into an argument (``--reporter=list,json C:/dev/repo/.worktrees/x/out.json``).
In WSL the same command must say ``npm``, use forward slashes and point into the Linux worktree.

Conservative by design: an argument is only touched when it is clearly a path. A regex or test filter such
as ``foo.test`` with an escaped dot or ``d+`` with a backslash is left alone.
"""
from __future__ import annotations

import re

_PATHLIKE = re.compile(r"[\w@.:/\\=,-]+")  # no spaces or shell/regex specials (no + * ? ( ) [ ] { } ^ $ |)
_DRIVE = re.compile(r"(?:^|[=,])[A-Za-z]:\\")  # C:\... at the start of an argument or after = or ,
_SEGMENTS = re.compile(r"[\w@-]\\[\w@.-]")  # word, backslash, word: client\e2e
_REGEX_ESCAPE = re.compile(r"\\[.dDwWsSbBnrt]")  # escaped dot, class or control: not a path separator
_WIN_SHIM = re.compile(r"(?i)\.(cmd|bat|exe)$")


def _is_win_path(a: str) -> bool:
    if not _PATHLIKE.fullmatch(a) or "\\" not in a:
        return False
    return bool(_DRIVE.search(a)) or (bool(_SEGMENTS.search(a)) and not _REGEX_ESCAPE.search(a))


def translate_cmd(args: list[str], win_root: str, wsl_root: str) -> list[str]:
    """``win_root``/``wsl_root``: the Windows worktree and the Linux worktree of THIS run (absolute)."""
    win_fwd = win_root.replace("\\", "/").rstrip("/")
    root = re.compile(re.escape(win_fwd) + r"(?=/|$)", re.IGNORECASE)  # whole path segments only (repo vs repo2)
    out: list[str] = []
    for i, arg in enumerate(args):
        a = arg.replace("\\", "/") if (i == 0 or _is_win_path(arg)) else arg  # the program is never a regex
        a = root.sub(lambda _m: wsl_root, a)
        if i == 0:
            a = _WIN_SHIM.sub("", a)  # only the program itself: npm.cmd -> npm
        out.append(a)
    return out
