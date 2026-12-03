"""The per-session lock of the confirmation drop file (campaign intent-pyramid, U2b-2; split from ``intent_confirmation``).

The lock is the EXISTENCE of a file, created with ``O_EXCL``. A holder that crashed leaves it behind, so a lock older than
:data:`STALE_AFTER_S` is taken over. The takeover used to be racy: process B saw a stale lock, process A took it over and created
its own fresh lock, then B moved A's LIVE lock away and created its own, so both held it. :func:`take_over_stale` therefore
serializes takers with a guard file and, inside it, records a token (inode and modification time) before the move and compares it
with the moved file after the move: a file that is not the one seen stale was a live lock, it is put back, and the caller simply
tries again. Residual limit (stated, not solved): a holder slower than the stale limit whose live lock is moved while a third process
creates its own in the vacant path before the put-back; the put-back then fails and BOTH may hold the lock (a double hold, not a
fail-closed skip). :func:`release` limits the damage on a best-effort basis: it checks that the file at the path is still the one
this holder created and only then unlinks it (a check, then an unlink: not atomic, so a holder can in rare interleavings still
delete a lock another holder just created). The real granularity is the kernel's coarse clock, and the token is sound because a stale lock's mtime is more than the stale limit old, so it never shares a tick with a new lock. A stale GUARD (older than :data:`GUARD_STALE_AFTER_S`) is dropped with a plain check-then-unlink, the same race in miniature (it exists only after a crashed taker; the token check inside still catches most interleavings).
"""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path

STALE_AFTER_S = 30
GUARD_STALE_AFTER_S = 2      # a taker holds its guard for milliseconds, so a guard this old is a crashed taker's: it must not stall every writer for the full lock limit


def _token(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return st.st_ino, st.st_mtime_ns


def _move_stale(path: Path) -> bool:
    try:
        seen = path.stat()
    except OSError:
        return False
    if time.time() - seen.st_mtime <= STALE_AFTER_S:
        return False
    token = (seen.st_ino, seen.st_mtime_ns)
    gone = path.with_name(f"{path.name}.stale{os.getpid()}-{uuid.uuid4().hex[:8]}")
    try:
        os.replace(path, gone)
    except OSError:
        return False
    try:
        if _token(gone) != token:        # not the lock seen stale: a live holder's (it released and a new one took over meanwhile); put it back
            try:
                os.link(gone, path)
            except FileExistsError:
                pass            # a new creator already took the vacant path: the double hold is the stated residual
            except OSError:     # no hard links on this file system: rename it back unless the path was taken meanwhile
                if not path.exists():
                    try:
                        os.rename(gone, path)
                    except OSError:
                        pass
            return False
        return True
    finally:
        try:
            gone.unlink()
        except OSError:
            pass


def take_over_stale(path: Path) -> bool:
    """Take over a stale lock; ``True`` only when the file moved away is the one seen stale.

    Two takers are serialized by a short guard file (``<lock>.takeover``, created ``O_EXCL``): one taker at a time inspects and
    moves, so two takers can never move each other's fresh lock. A guard older than :data:`GUARD_STALE_AFTER_S` is a crashed
    taker's and is dropped (the caller retries, so a crash costs about two seconds, not the full stale limit). The token check inside stays for the one case the guard cannot cover: a holder that was merely slow (over the limit)
    releases and a new holder creates its lock between the stat and the move."""
    guard = path.with_name(path.name + ".takeover")
    try:
        gfd = os.open(str(guard), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            if time.time() - guard.stat().st_mtime > GUARD_STALE_AFTER_S:
                guard.unlink()
        except OSError:
            pass
        return False
    except OSError:
        return False
    try:
        return _move_stale(path)
    finally:
        os.close(gfd)
        try:
            guard.unlink()
        except OSError:
            pass


def acquire(path: Path):
    """An open file descriptor holding the lock, or ``None`` after about five seconds."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(200):
        try:
            return os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            take_over_stale(path)
            time.sleep(0.025)
    return None


def token_of(path: Path) -> tuple[int, int] | None:
    """The token of the lock file just created, taken with the same ``stat`` call :func:`release` uses later (an ``fstat`` and a
    ``stat`` may disagree on some platforms, and a disagreement would leave the lock behind)."""
    return _token(path)


def release(path: Path, fd: int, token: tuple[int, int] | None) -> None:
    """Close the lock and, as a best-effort check-then-unlink, remove it only if the file at ``path`` is still the one ``token`` names."""
    os.close(fd)
    if _token(path) == token:
        try:
            path.unlink()
        except OSError:
            pass
