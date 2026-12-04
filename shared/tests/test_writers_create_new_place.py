"""R3-2: with the writer switch on, a writer that creates a moving file in a fresh project makes the new folder
itself. The writers that go through ``durable_atomic_write`` already did; these are the ones that wrote bare."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from lib import shipwright_paths as sp  # noqa: E402


@pytest.fixture(autouse=True)
def flipped(monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(sp, "FLIPPED", True)


def _only_at_new_place(root: Path, key: str) -> None:
    assert (root / sp.new_rel(key)).is_file(), "the writer did not create the file at the new place"
    assert not (root / sp.legacy_rel(key)).exists(), "the writer recreated the root file"


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("skill", ["run", "project", "plan", "build", "security", "compliance"])
def test_write_config_creates_the_folder(tmp_path, skill):
    from lib import config  # noqa: PLC0415
    config.write_config(skill, tmp_path, {"status": "complete"})
    _only_at_new_place(tmp_path, config.CONFIG_KEYS[skill])
    assert config.read_config(skill, tmp_path) == {"status": "complete"}


@pytest.mark.covers("FR-01.11")
def test_the_event_log_stays_at_the_root(tmp_path):
    from lib import config  # noqa: PLC0415
    config.write_config("events", tmp_path, {})
    assert (tmp_path / "shipwright_events.jsonl").is_file() and not (tmp_path / ".shipwright" / "config").exists()


@pytest.mark.covers("FR-01.11")
def test_the_dev_server_record_goes_to_runtime(tmp_path):
    from dev_server import state  # noqa: PLC0415
    state._save_state(tmp_path, {"pid": 1})
    assert (tmp_path / ".shipwright" / "runtime" / "shipwright_dev_server.json").is_file()
    assert not (tmp_path / "shipwright_dev_server.json").exists()


@pytest.mark.covers("FR-01.11")
def test_the_sync_config_layout_key_is_written_at_the_new_place(tmp_path):
    from lib import events_sentinel  # noqa: PLC0415
    assert events_sentinel.ensure_layout_key(tmp_path) is True
    _only_at_new_place(tmp_path, "sync_config")


@pytest.mark.covers("FR-01.11")
def test_the_ac_coverage_baseline_is_written_at_the_new_place(tmp_path, monkeypatch):
    from types import SimpleNamespace  # noqa: PLC0415
    from tools import check_ac_coverage_ratchet as ratchet  # noqa: PLC0415
    monkeypatch.setattr(ratchet, "_read_head_manifest", lambda root: {})
    monkeypatch.setattr(ratchet, "_read_worktree_spec_texts", lambda root, manifest: {})
    monkeypatch.setattr(ratchet, "read_binding_state", lambda texts, manifest: SimpleNamespace(unbound=[], warnings=[]))
    assert ratchet._run_gate(tmp_path, sp.path("ac_coverage_baseline", tmp_path), True) == 0
    _only_at_new_place(tmp_path, "ac_coverage_baseline")


@pytest.mark.covers("FR-01.11")
def test_ensure_parent_creates_only_below_an_existing_project_root(tmp_path):
    inside = tmp_path / ".shipwright" / "config" / "x.json"
    sp.ensure_parent(inside, tmp_path)
    assert inside.parent.is_dir()
    gone = tmp_path / "no-such-project"
    sp.ensure_parent(gone / ".shipwright" / "config" / "x.json", gone)
    assert not gone.exists()
    sp.ensure_parent(tmp_path.parent / "elsewhere-r3" / "x.json", tmp_path)  # outside the root: never created
    assert not (tmp_path.parent / "elsewhere-r3").exists()


@pytest.mark.covers("FR-01.11")
def test_the_layout_key_writer_creates_nothing_for_a_missing_project_root(tmp_path, monkeypatch):
    from lib import events_sentinel  # noqa: PLC0415
    monkeypatch.setattr(sp, "FLIPPED", False)
    gone = tmp_path / "no-such-project"
    with pytest.raises(OSError):
        events_sentinel.ensure_layout_key(gone)
    assert not gone.exists()
