"""Release-aware refresh of the plugin cache (stdlib only), used by ``ensure_shared_cache``.

A tree can be complete and still hold the previous release, so the file-set check alone never repairs it.
A release is the ``version`` of a tree's ``.claude-plugin/plugin.json``; directory names are not trusted
(a developer cache is synced into the existing directory). Equal release does not prove equal code.

``incomplete`` is the caller's file-set check (``True`` short, ``False`` whole, ``None`` unknown) and
``key`` its version ordering.

The stamp ``<cache>/.shared-release`` asserts: ``shared/`` was copied whole from the same-name marketplace
clone at this release. It reads ``copying`` while a copy into ``shared/`` is unfinished.

A tree that is, or contains, a link or junction is never written: it is judged by its file set and named on
stderr. Files an older release left behind stay.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import stat
import sys
from pathlib import Path

_MANIFEST = Path(".claude-plugin") / "plugin.json"
STAMP_NAME = ".shared-release"
_IN_FLIGHT = "copying"


def release(tree: Path) -> str | None:
    try:
        version = json.loads((tree / _MANIFEST).read_text(encoding="utf-8-sig"))["version"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return version if isinstance(version, str) and version else None


def highest_release(trees, key) -> str | None:
    found = [r for r in map(release, trees) if r is not None]
    return max(found, key=key) if found else None


def _releases(authoritative: Path | None, installed, key) -> tuple[str | None, str | None]:
    """``(marketplace clone, installed plugins)``."""
    if authoritative is None:
        return None, None
    clone = authoritative.parent / "plugins"
    trees = sorted(clone.glob("shipwright-*")) if clone.is_dir() else []
    return highest_release(trees, key), highest_release(installed, key)


def _read_stamp(cache_root: Path) -> str | None:
    try:
        return (cache_root / STAMP_NAME).read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        return None


def _write_atomically(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _is_junction(path: str | Path) -> bool:
    """A Windows mount point. Other reparse points (cloud folders) are ordinary directories here."""
    try:
        tag = getattr(os.lstat(path), "st_reparse_tag", 0)
    except OSError:
        return False
    return bool(tag) and tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", None)


def _linked(tree: Path, ignore) -> bool:
    """``True`` when a copy into ``tree`` could land outside it."""
    if tree.is_symlink() or _is_junction(tree):
        return True
    for current, dirs, files in os.walk(tree):
        skipped = ignore(current, dirs + files)
        dirs[:] = [d for d in dirs if d not in skipped]
        for name in dirs + [f for f in files if f not in skipped]:
            entry = os.path.join(current, name)
            if os.path.islink(entry) or _is_junction(entry):
                return True
    return False


def _left_alone(tree: Path, whole: bool) -> bool:
    print(f"shipwright: {tree} is or contains a link, so it is not updated. Remove the link to let the "
          "session start refresh it.", file=sys.stderr)
    return whole


def _replace_file(src: str, dst: str) -> str:
    """One file, swapped in whole: a running session never reads a half-written module."""
    tmp = f"{dst}.tmp-{os.getpid()}"
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return dst


def _add_file(src: str, dst: str) -> str:
    return dst if os.path.lexists(dst) else _replace_file(src, dst)


def _points_at(src: Path, dst: Path) -> bool:
    try:
        return dst.resolve(strict=True) == src.resolve(strict=True)
    except OSError:
        return False


def _overlay(src: Path, dst: Path, ignore) -> None:
    """Copy ``src`` over ``dst``, the manifest removed first and written last: an interrupted copy stays stale."""
    manifest = dst / _MANIFEST
    if (src / _MANIFEST).is_file():
        manifest.unlink(missing_ok=True)

    def skip(current: str, names: list[str]) -> set[str]:
        out = set(ignore(current, names))
        if Path(current) == src / _MANIFEST.parent:
            out.add(_MANIFEST.name)
        return out

    shutil.copytree(src, dst, ignore=skip, dirs_exist_ok=True, copy_function=_replace_file)
    if (src / _MANIFEST).is_file():
        manifest.parent.mkdir(parents=True, exist_ok=True)
        _write_atomically(manifest, (src / _MANIFEST).read_bytes())


def mirror_current(src: Path, dst: Path, ignore, incomplete) -> bool:
    """Read-only: the verdict ``refresh_mirror`` would reach for a tree it need not (or must not) write."""
    if dst.is_symlink():
        return _points_at(src, dst)
    if _is_junction(dst):
        return incomplete(src, dst) is False  # never written, so judged by its files alone
    wanted = release(src)
    if wanted is None or release(dst) == wanted:
        return incomplete(src, dst) is False
    return dst.is_dir() and _linked(dst, ignore) and incomplete(src, dst) is False


def _relink(cache_root: Path, src: Path, dst: Path) -> bool:
    """Re-point a link into an older (or removed) version of the same plugin; any other link is not ours."""
    target = Path(os.path.realpath(dst))
    if target.parent != Path(os.path.realpath(cache_root / dst.name)) or release(src) is None:
        return False
    tmp = dst.with_name(f".{dst.name}.relink")
    try:
        tmp.unlink(missing_ok=True)
        os.symlink(src, tmp, target_is_directory=True)
        os.replace(tmp, dst)
    except OSError as exc:
        if tmp.is_symlink():
            tmp.unlink(missing_ok=True)
        print(f"shipwright: could not re-point {dst.name} ({exc})", file=sys.stderr)
        return False
    return True


def refresh_mirror(cache_root: Path, src: Path, dst: Path, ignore, incomplete) -> tuple[bool, bool]:
    """``(changed, current)`` for one plugin mirror. Never writes through a link or a junction."""
    if dst.is_symlink():
        if _points_at(src, dst):
            return False, True
        changed = _relink(cache_root, src, dst)
        return changed, changed and _points_at(src, dst)
    wanted = release(src)
    if wanted is None or release(dst) == wanted:  # the release matches: only the file set decides
        state = incomplete(src, dst)
        if state is not True:
            return False, state is False  # unreadable tree: unknown, so not copied
    if dst.exists() and _linked(dst, ignore):
        return False, _left_alone(dst, incomplete(src, dst) is False)
    try:
        _overlay(src, dst, ignore)
    except OSError:
        return False, False
    return True, mirror_current(src, dst, ignore, incomplete)


def shared_current(cache_root: Path, authoritative: Path | None, shared: Path, installed, key, ignore,
                   incomplete) -> bool:
    """Read-only: is a ``shared/`` that carries the sentinel the one to run?"""
    if authoritative is None:
        return False
    if shared.is_symlink() or _is_junction(shared):
        return incomplete(authoritative, shared) is False  # somebody else's tree: judged, never written
    clone, wanted = _releases(authoritative, installed, key)
    stamp = _read_stamp(cache_root)
    if stamp != _IN_FLIGHT:
        if clone and wanted and clone != wanted:  # short of files: the repair adds them, overwriting none
            return incomplete(authoritative, shared) is False
        if not (clone and wanted) or stamp == wanted:
            return incomplete(authoritative, shared) is False
    # The stamp does not vouch for it: only a tree that is never written may still be judged by its files.
    return _linked(shared, ignore) and incomplete(authoritative, shared) is False


def refresh_shared(cache_root: Path, shared: Path, authoritative: Path | None, fallback: Path | None,
                   installed, key, ignore, incomplete) -> tuple[bool, bool]:
    """``(changed, current)``. ``fallback`` restores a ``shared/`` that lost its sentinel (``None``: it has it)."""
    if shared.is_symlink() or _is_junction(shared):
        current = shared_current(cache_root, authoritative, shared, installed, key, ignore, incomplete)
        clone, wanted = _releases(authoritative, installed, key)
        if not current or _read_stamp(cache_root) != wanted:
            _left_alone(shared, current)
        return False, current
    clone, wanted = _releases(authoritative, installed, key)
    add_only = False
    if fallback is None:
        if authoritative is None:
            return False, False
        mismatch = bool(clone and wanted and clone != wanted)
        differs = (f"the marketplace clone is release {clone}, the installed plugins are {wanted}. "
                   "Update the Shipwright plugins.")
        if shared_current(cache_root, authoritative, shared, installed, key, ignore, incomplete):
            if mismatch:
                print(f"shipwright: shared/ left as it is: {differs}", file=sys.stderr)
            return False, True
        # An unfinished copy is completed from the clone whatever its release: one release beats two halves.
        state = incomplete(authoritative, shared)
        unfinished = _read_stamp(cache_root) == _IN_FLIGHT
        if state is None or (not (clone and wanted) and state is not True and not unfinished):
            return False, False  # an unreadable tree is unknown, so not copied
        add_only = mismatch and not unfinished
    source = fallback or authoritative
    if shared.exists() and _linked(shared, ignore):
        return False, _left_alone(shared, incomplete(source, shared) is False)
    stamp = cache_root / STAMP_NAME
    try:
        if add_only:  # the tree is then mixed: no stamp, so matching releases copy it whole again
            print(f"shipwright: adding the files shared/ is missing: {differs}", file=sys.stderr)
            stamp.unlink(missing_ok=True)
            with contextlib.suppress(OSError):  # the file set below is the verdict
                shutil.copytree(source, shared, ignore=ignore, dirs_exist_ok=True, copy_function=_add_file)
            return True, incomplete(source, shared) is False
        _write_atomically(stamp, _IN_FLIGHT.encode("utf-8"))
        shutil.copytree(source, shared, ignore=ignore, dirs_exist_ok=True, copy_function=_replace_file)
        if authoritative is None or incomplete(authoritative, shared) is not False:
            return True, False
        if source == authoritative and clone:
            _write_atomically(stamp, clone.encode("utf-8"))
        else:
            stamp.unlink(missing_ok=True)
    except OSError:
        return False, False
    return True, True
