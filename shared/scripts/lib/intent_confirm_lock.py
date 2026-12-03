"""The per-session lock of the confirmation drop file (campaign intent-pyramid, U2b-2; split from ``intent_confirmation``).

The lock is the EXISTENCE of a file, created with ``O_EXCL``. A holder that crashed leaves it behind, so a lock older than
:data:`STALE_AFTER_S` is taken over. The takeover used to be racy: process B saw a stale lock, process A took it over and created
its own fresh lock, then B moved A's LIVE lock away and created its own, so both held it. :func:`take_over_stale` therefore
serializes takers with a guard file and, inside it, records a token (inode and modification time) before the move and compares it
with the moved file after the move: a file that is not the one seen stale was a live lock, it is put back, and the caller simply
tries again. Residual limit (stated, not solved): a holder slower than the stale limit that releases while a third process creates
its lock in the microseconds between the move and the put-back; the put-back then fails and that lock is lost. mtime granularity
is the file system's (100 ns on NTFS, ns on ext4); a coarse one only weakens the token, not the guard.
"""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path

STALE_AFTER_S = 30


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
    moves, so two takers can never move each other's fresh lock. A guard older than the stale limit is a crashed taker's and is
    dropped. The token check inside stays for the one case the guard cannot cover: a holder that was merely slow (over the limit)
    releases and a new holder creates its lock between the stat and the move."""
    guard = path.with_name(path.name + ".takeover")
    try:
        gfd = os.open(str(guard), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            if time.time() - guard.stat().st_mtime > STALE_AFTER_S:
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
