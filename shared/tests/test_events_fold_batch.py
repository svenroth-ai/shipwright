"""The fold reads every base blob it compares in ONE git process (iterate-2026-11-30-shared-tests-duration).

One ``git cat-file blob`` per drop cost a fold of a few hundred drops about a minute on Windows (the two slowest
tests of the shared suite there). The batch must answer exactly like the single-file reader, whatever it is asked.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))  # after shared/scripts: tests/ has its own `tools`
from _events_fold_helpers import commit, drop, ev, make_repo, put  # noqa: E402

from lib import events_fold_io  # noqa: E402
from lib.events_fold import plan_fold, plan_quarantine  # noqa: E402
from lib.events_fold_io import blob, blobs  # noqa: E402
from lib.events_log import DROPS_DIR  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def _repo(tmp_path: Path) -> Path:
    root = make_repo(tmp_path)
    drop(root, "run-old", ev("e1"), ev("e2"))
    put(root, DROPS_DIR, "empty--aaaaaaaa--00000001.jsonl")
    (root / "with space.txt").write_bytes(b"a\r\nb\n\x00c")
    commit(root, "drops")
    return root


def test_batched_blob_reads_answer_exactly_like_one_read_per_file(tmp_path):
    """Present, empty, missing, a folder, a path with a space or a line break, an unknown revision."""
    root = _repo(tmp_path)
    names = sorted(f"{DROPS_DIR}/{p.name}" for p in (root / DROPS_DIR).glob("*.jsonl"))
    paths = [*names, "with space.txt", f"{DROPS_DIR}/gone--aaaaaaaa--00000001.jsonl", DROPS_DIR, "line\nbreak.jsonl"]
    for rev in ("HEAD", "HEAD~1", "no-such-rev"):
        assert blobs(root, rev, paths) == {p: blob(root, rev, p) for p in paths}
    old = f"{DROPS_DIR}/run-old--aaaaaaaa--00000001.jsonl"
    assert blobs(root, "HEAD", [old, old]) == {old: (root / old).read_bytes()} and (root / old).read_bytes()
    assert blobs(root, "HEAD", [DROPS_DIR]) == {DROPS_DIR: None}


def test_outside_a_repository_every_answer_is_the_single_readers_none(tmp_path):
    outside = tmp_path / "not-a-repo"
    outside.mkdir()
    assert blobs(outside, "HEAD", [f"{DROPS_DIR}/a.jsonl"]) == {f"{DROPS_DIR}/a.jsonl": None}


def test_a_plan_spawns_one_blob_reader_however_many_drops(tmp_path, monkeypatch):
    """The point of the batch: neither the fold nor the quarantine plan reads base blobs one process per drop."""
    root = make_repo(tmp_path)
    for i in range(12):
        drop(root, f"run-{i:02d}", ev(f"e{i}"))
    commit(root, "drops")
    single = []
    real = events_fold_io.blob
    monkeypatch.setattr(events_fold_io, "blob", lambda *a: single.append(a) or real(*a))
    plan = plan_fold(root)
    assert len(plan.selected) == 12 and plan_quarantine(root) == [] and single == []


def test_a_record_cut_short_and_every_one_after_it_go_to_the_single_reader(tmp_path, monkeypatch):
    """A batch whose output ends inside a record (or drops its newline) never hands back partial bytes."""
    root = _repo(tmp_path)
    names = sorted(f"{DROPS_DIR}/{p.name}" for p in (root / DROPS_DIR).glob("*.jsonl")) + ["with space.txt"]
    want = {p: blob(root, "HEAD", p) for p in names}
    real_run = events_fold_io.subprocess.run
    for cut in (-1, -2, -5):  # drop the last newline / one content byte / a few bytes
        def short(cmd, *a, _cut=cut, **kw):
            proc = real_run(cmd, *a, **kw)
            if "--batch" in cmd:
                proc.stdout = proc.stdout[:_cut]
            return proc
        monkeypatch.setattr(events_fold_io.subprocess, "run", short)
        assert blobs(root, "HEAD", names) == want


def test_a_revision_or_path_the_batch_protocol_cannot_carry_is_asked_one_by_one(tmp_path, monkeypatch):
    """A line break in the revision would shift every answer by one; a non-UTF-8 name cannot be encoded."""
    root = _repo(tmp_path)
    old = f"{DROPS_DIR}/run-old--aaaaaaaa--00000001.jsonl"
    odd = f"{DROPS_DIR}/odd-\udcff.jsonl"
    asked = []
    real = events_fold_io.blob
    monkeypatch.setattr(events_fold_io, "blob", lambda *a: asked.append(a[1:]) or real(*a))
    for rev in ("HEAD\nHEAD", "HEAD\udcff"):
        asked.clear()
        assert blobs(root, rev, [old]) == {old: real(root, rev, old)} and asked == [(rev, old)]
    asked.clear()
    assert blobs(root, "HEAD", [old, odd]) == {old: (root / old).read_bytes(), odd: None}
    assert asked == [("HEAD", odd)]


def test_a_batch_that_times_out_or_cannot_start_leaves_every_answer_to_the_single_reader(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    names = sorted(f"{DROPS_DIR}/{p.name}" for p in (root / DROPS_DIR).glob("*.jsonl"))
    want = {p: blob(root, "HEAD", p) for p in names}
    real_run = events_fold_io.subprocess.run
    for exc in (events_fold_io.subprocess.TimeoutExpired("git", 120), OSError("no git")):
        def failing(cmd, *a, _exc=exc, **kw):
            if "--batch" in cmd:
                raise _exc
            return real_run(cmd, *a, **kw)
        monkeypatch.setattr(events_fold_io.subprocess, "run", failing)
        assert blobs(root, "HEAD", names) == want


def test_a_missing_path_that_reads_like_a_record_header_stays_missing(tmp_path):
    """git echoes a missing request back verbatim; a name ending in "<sha> blob <n>" must not pass as a blob."""
    root = _repo(tmp_path)
    tricky = f"x {'0' * 40} blob 3"
    old = f"{DROPS_DIR}/run-old--aaaaaaaa--00000001.jsonl"
    assert blobs(root, "HEAD", [tricky, old]) == {tricky: None, old: (root / old).read_bytes()}
