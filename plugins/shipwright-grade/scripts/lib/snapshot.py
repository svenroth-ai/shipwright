"""snapshot — a throwaway copy of exactly what a local folder's commit holds.

A folder on this machine is graded the way a fresh clone of its commit would be: uncommitted and
untracked files are not part of it (finding F-07). The copy is a new, empty repository that
borrows the objects of the named one, so nothing is written to the named repository and none of
its local configuration (hooks, filter commands) applies to the checkout.
"""

from __future__ import annotations

import os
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
    # No commit yet: the folder is graded as it lies. A HEAD naming a missing object
    # still resolves here, and the checkout below then fails.
    head = _line(["rev-parse", "-q", "--verify", "HEAD"], source)
    if head is None:
        return None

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
        # The commit's own attributes could pick a filter the user configured.
        rc, _ = run_git(["-c", "core.longpaths=true", "-c", f"core.attributesFile={os.devnull}",
                         "checkout", "-q", "--detach", head],
                        top, timeout=_CHECKOUT_TIMEOUT_SECONDS, own_config_only=True)
        if rc != 0:
            return None
        graded = top / prefix
        # the commit can hold a link where the folder has a directory: never leave the copy
        if not graded.resolve().is_relative_to(top.resolve()):
            return None
        if not graded.is_dir():  # the commit holds nothing of this folder
            return None
    except (OSError, RuntimeError):  # RuntimeError: a link loop
        return None
    return graded


@contextmanager
def committed_copy(source: Path) -> Iterator[Path | None]:
    """Yield a copy of what ``source``'s commit holds, purged on exit; ``None`` if it cannot be made."""
    with tempfile.TemporaryDirectory(prefix="shipwright-grade-", ignore_cleanup_errors=True) as tmp:
        try:
            yield _materialise(source, Path(tmp).resolve())
        finally:
            if os.name == "nt":  # checked out with long paths: only this form deletes them
                shutil.rmtree("\\\\?\\" + tmp, ignore_errors=True)
