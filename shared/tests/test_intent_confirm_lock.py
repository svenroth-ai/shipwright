"""U2b-2: the confirmation drop file's lock (stale takeover race, release of the own lock only). In-process, no processes."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from lib import intent_confirm_lock as lock
from lib import intent_confirmation as ic
from shared.tests._intent_question_helpers import SAMPLE, records_for
from lib.intent_parser import parse_intent
from lib.intent_question import group_questions

pytestmark = pytest.mark.covers("FR-01.11/AC93")


def _stale(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    old = time.time() - 3600
    os.utime(path, (old, old))


def test_a_stale_lock_is_taken_over_once(tmp_path):
    path = tmp_path / "locks" / "s1"
    _stale(path)
    assert lock.take_over_stale(path) is True and not path.exists()
    assert lock.take_over_stale(path) is False                    # nothing to take over
    path.write_bytes(b"")
    assert lock.take_over_stale(path) is False and path.exists()    # a fresh lock is left alone


def test_a_second_taker_is_turned_away_while_one_is_moving_the_lock(tmp_path):
    path = tmp_path / "locks" / "s1"
    _stale(path)
    guard = path.with_name(path.name + ".takeover")
    os.close(os.open(str(guard), os.O_CREAT | os.O_EXCL | os.O_WRONLY))        # taker B is inside its takeover
    assert lock.take_over_stale(path) is False and path.exists()                # taker A leaves the lock alone
    old = time.time() - 3600
    os.utime(guard, (old, old))                                                  # B crashed: its guard is dropped, the next try works
    assert lock.take_over_stale(path) is False and not guard.exists()
    assert lock.take_over_stale(path) is True


def test_a_live_lock_that_replaced_the_stale_one_during_the_move_is_put_back(tmp_path, monkeypatch):
    """Forced interleaving of the case the guard cannot cover: the stale holder was only slow, it releases and a new holder creates its
    lock after the taker has seen the old one and before the taker moves it. The taker must notice and put the live lock back."""
    path = tmp_path / "locks" / "s1"
    _stale(path)
    real_replace, calls = os.replace, []

    def interleaved(src, dst):
        if not calls:
            calls.append("swap")
            path.unlink()                                                        # the slow holder releases ...
            os.close(os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY))   # ... and a new holder takes the lock (held by existence)
        return real_replace(src, dst)

    monkeypatch.setattr(lock.os, "replace", interleaved)
    assert lock.take_over_stale(path) is False                                   # the taker refuses what it moved: it was the new holder's lock
    monkeypatch.undo()
    assert path.exists(), "the live lock must be back in place"
    with pytest.raises(FileExistsError):                                         # so nobody else can create their own
        os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    assert not list(path.parent.glob("*.stale*")) and not list(path.parent.glob("*.takeover")), "nothing may be left behind"


def test_acquire_gives_the_lock_once_and_append_records_still_works_through_it(tmp_path):
    path = tmp_path / "locks" / "s1"
    fd = lock.acquire(path)
    assert fd is not None
    os.close(fd)
    path.unlink()
    doc = parse_intent(SAMPLE)
    q = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "capabilities", None, "en")[0]
    (rec,) = records_for([q], SAMPLE, {q["question"]: "Accept"}, rendered=False)
    assert ic.append_records(tmp_path, "s1", "t1", [rec]) == 1


def test_release_only_removes_the_holders_own_lock(tmp_path):
    path = tmp_path / "locks" / "s1"
    fd = lock.acquire(path)
    lock.release(path, fd, lock.token_of(path))
    assert not path.exists()
    fd = lock.acquire(path)
    token = lock.token_of(path)
    os.close(fd)
    path.unlink()
    _stale(path)                                                             # another holder took over: a different file at the path
    os.utime(path, None)                                                     # (fresh again, with its own mtime)
    new = path.stat()
    spare = os.open(str(tmp_path / "spare"), os.O_CREAT | os.O_WRONLY)
    lock.release(path, spare, (token[0], token[1] - 1))                      # the first holder releases late with its own, different token
    assert path.exists() and path.stat().st_mtime_ns == new.st_mtime_ns      # the new holder's lock is untouched
