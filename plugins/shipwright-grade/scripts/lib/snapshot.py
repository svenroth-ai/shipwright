"""snapshot — a throwaway copy of exactly what a local folder's commit holds.

A folder on this machine is graded the way a fresh clone of its commit would be: uncommitted and
untracked files are not part of it (finding F-07). The copy is a new, empty repository that
borrows the objects of the named one, so nothing is written to the named repository and none of
its local configuration (hooks, filter commands) applies to the checkout.
"""

from __future__ import annotations

import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from git_exec import run_git

_CHECKOUT_TIMEOUT_SECONDS = 120


def _line(args: list[str], cwd: Path) -> str | None:
    rc, out = run_git(args, cwd, timeout=15)
    return out.strip() if rc == 0 else None


def _materialise(source: Path, tmp: Path) -> Path | None:
    """Check ``source``'s commit out under ``tmp``; ``None`` when that is not possible."""
    absolute = ["rev-parse", "--path-format=absolute", "--git-path"]
    objects = _line([*absolute, "objects"], source)
    shallow = _line([*absolute, "shallow"], source)
    object_format = _line(["rev-parse", "--show-object-format"], source)
    prefix = _line(["rev-parse", "--show-prefix"], source)
    if objects is None or shallow is None or object_format is None or prefix is None:
        return None
    head = _line(["rev-parse", "-q", "--verify", "HEAD^{commit}"], source)

    # The report names the graded folder, so the copy keeps the folder's name.
    top = tmp / ("repo" if prefix else source.name or "repository")
    rc, _ = run_git(["init", "-q", "--template=", f"--object-format={object_format}", str(top)], tmp)
    if rc != 0:
        return None
    try:
        info = top / ".git" / "objects" / "info"
        info.mkdir(parents=True, exist_ok=True)
        (info / "alternates").write_bytes((objects + "\n").encode("utf-8"))
        if Path(shallow).is_file():  # the same cut of history as the named repository
            shutil.copyfile(shallow, top / ".git" / "shallow")
        if head:  # a repository without a commit holds nothing
            rc, _ = run_git(["-c", "core.longpaths=true", "checkout", "-q", "--detach", head],
                            top, timeout=_CHECKOUT_TIMEOUT_SECONDS)
            if rc != 0:
                return None
        graded = top / prefix
        graded.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    return graded


@contextmanager
def committed_copy(source: Path) -> Iterator[Path | None]:
    """Yield a copy of what ``source``'s commit holds, purged on exit; ``None`` if it cannot be made."""
    with tempfile.TemporaryDirectory(prefix="shipwright-grade-", ignore_cleanup_errors=True) as tmp:
        yield _materialise(source, Path(tmp).resolve())
