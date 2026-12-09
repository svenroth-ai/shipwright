"""An old and a newer event log side by side are told apart by their events, never by file dates (FR-01.18/AC02, finding F-08)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from conftest import build_repo, require_git
from routing import STATE_STALE, STATE_VALID, _events_path, _jsonl_records, decide_routing
from event_log_pick import newest_event_time, pick

pytestmark = pytest.mark.covers("FR-01.18/AC02")

_HEAD = "feedface0000"
_RTM = "# Traceability Matrix\n"
_OLD_LOG = '{"type": "work_completed", "id": "old", "commit": "deadbeef0001", "ts": "2024-01-01T09:00:00+00:00"}\n'
_NEW_DROP = '{"type": "work_completed", "id": "new", "commit": "", "ts": "2024-02-01T09:00:00+00:00"}\n'
_OLDER_DROP = '{"type": "work_completed", "id": "older", "commit": "", "ts": "2023-12-01T09:00:00+00:00"}\n'
_DROP_PATH = ".shipwright/events/drops/run-a--aaaaaaaa--00000001.jsonl"


def _repo(root: Path, drop: str) -> Path:
    require_git()
    return build_repo(root, [
        {"subject": "chore: seed (#1)", "date": "2024-01-01T09:00:00",
         "files": {"pyproject.toml": '[project]\nname = "s"\n', "shipwright_events.jsonl": _OLD_LOG,
                   _DROP_PATH: drop, ".shipwright/compliance/traceability-matrix.md": _RTM}},
    ])


def _dates(root: Path, legacy_time: int, drop_time: int) -> None:
    os.utime(root / "shipwright_events.jsonl", (legacy_time, legacy_time))
    os.utime(root / _DROP_PATH, (drop_time, drop_time))


@pytest.mark.parametrize("legacy_time,drop_time", [(1_000_000, 2_000_000), (2_000_000, 1_000_000)])
def test_newer_event_decides_whatever_the_file_dates_say(tmp_path, legacy_time, drop_time):
    root = _repo(tmp_path / "r", _NEW_DROP)
    _dates(root, legacy_time, drop_time)
    decision = decide_routing(root, head_sha=_HEAD)
    assert (decision.state, decision.detected_mode) == (STATE_VALID, "authoritative")


@pytest.mark.parametrize("legacy_time,drop_time", [(1_000_000, 2_000_000), (2_000_000, 1_000_000)])
def test_older_drop_never_hides_the_newer_old_log(tmp_path, legacy_time, drop_time):
    root = _repo(tmp_path / "r", _OLDER_DROP)
    _dates(root, legacy_time, drop_time)
    assert decide_routing(root, head_sha=_HEAD).state == STATE_STALE
    assert _events_path(root) == root / "shipwright_events.jsonl"


def test_drops_without_a_timestamp_are_ordered_by_name_and_the_old_log_keeps_the_tie(tmp_path):
    split = _jsonl_records().split_records
    names = {n: tmp_path / n for n in ("a.jsonl", "b.jsonl", "legacy.jsonl")}
    for path in names.values():
        path.write_text('{"id": "x"}\n', encoding="utf-8")
    os.utime(names["a.jsonl"], (2_000_000, 2_000_000))
    os.utime(names["b.jsonl"], (1_000_000, 1_000_000))
    read = lambda p: p.read_text(encoding="utf-8")  # noqa: E731
    assert pick(names["legacy.jsonl"], [names["a.jsonl"], names["b.jsonl"]], read, split) == names["legacy.jsonl"]
    assert pick(None, [names["a.jsonl"], names["b.jsonl"]], read, split) == names["b.jsonl"]
    assert newest_event_time('{"ts": "not a time"}\n', split) is None


def test_one_candidate_with_a_timestamp_beats_one_without_and_a_bad_record_is_skipped(tmp_path):
    split = _jsonl_records().split_records
    stamped, bare = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    stamped.write_text('{"ts": "broken"}\n{"ts": "2024-05-01T10:00:00+02:00"}\n{"id": "half', encoding="utf-8")
    bare.write_text('{"id": "x"}\n', encoding="utf-8")
    read = lambda p: p.read_text(encoding="utf-8")  # noqa: E731
    assert pick(bare, [stamped], read, split) == stamped
    assert pick(stamped, [bare], read, split) == stamped
