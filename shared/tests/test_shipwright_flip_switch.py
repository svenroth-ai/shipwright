"""R3-0: the writer-flip switch of the resolver. Off, the R1/R2 table holds; on, a file that exists nowhere
resolves to the new place and a real root file with no migrated copy is a loud error."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from lib import shipwright_paths as sp  # noqa: E402

MOVING = [k for k in sp.keys_of(moves=True) if sp.new_rel(k)]
REGENERATED = [k for k in MOVING if sp.spec(k).kind == sp.STATE]
KEPT = [k for k in MOVING if k not in REGENERATED]


def _put(root: Path, rel: str, data: bytes | str = "{}") -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


@pytest.fixture
def flipped(monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(sp, "FLIPPED", True)


@pytest.mark.covers("FR-01.11")
def test_the_switch_is_on_in_this_release_and_off_for_an_ordinary_test(monkeypatch):
    monkeypatch.delenv(sp.TEST_FLIPPED_ENV, raising=False)  # the default, whatever the launch environment sets
    assert sp.FLIPPED is True
    assert sp._flipped() is False  # an ordinary test run keeps the legacy layout (SHIPWRIGHT_TEST_FLIPPED unset)


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("key", MOVING)
def test_off_a_missing_file_still_resolves_to_the_root(tmp_path, key):
    assert sp.path(key, tmp_path) == tmp_path / sp.legacy_rel(key)


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("key", MOVING)
def test_on_a_missing_file_resolves_to_the_new_place(tmp_path, flipped, key):
    assert sp.path(key, tmp_path) == tmp_path / sp.new_rel(key)


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("key", MOVING)
def test_on_a_real_root_file_without_a_migrated_copy_is_an_error(tmp_path, flipped, key):
    _put(tmp_path, sp.legacy_rel(key))
    with pytest.raises(Exception) as err:
        sp.path(key, tmp_path)
    assert getattr(err.value, "code", None) == "root_after_flip"
    assert err.value.paths == (str(tmp_path / sp.new_rel(key)), str(tmp_path / sp.legacy_rel(key)))
    assert str(tmp_path / sp.new_rel(key)) in str(err.value)
    assert "docs/migrations/root-files-into-config.md" in str(err.value)
    assert f"delete {tmp_path / sp.legacy_rel(key)}" in str(err.value)  # the way out of a stale regenerated file


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("key", MOVING)
def test_off_the_same_root_file_is_still_found(tmp_path, key):
    _put(tmp_path, sp.legacy_rel(key))
    assert sp.path(key, tmp_path) == tmp_path / sp.legacy_rel(key)


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("key", KEPT)
def test_on_a_migrated_file_is_found_and_both_copies_stay_an_error(tmp_path, flipped, key):
    _put(tmp_path, sp.new_rel(key))
    assert sp.path(key, tmp_path) == tmp_path / sp.new_rel(key)
    _put(tmp_path, sp.legacy_rel(key))
    with pytest.raises(Exception) as err:
        sp.path(key, tmp_path)
    assert getattr(err.value, "code", None) == "both_copies"


@pytest.mark.covers("FR-01.11")
def test_on_the_stub_rows_are_unchanged(tmp_path, flipped):
    from lib import shipwright_pointer as ptr  # noqa: PLC0415
    _put(tmp_path, sp.legacy_rel("run_config"), ptr.render("0.38.0"))
    with pytest.raises(Exception) as err:
        sp.path("run_config", tmp_path)
    assert getattr(err.value, "code", None) == "incomplete_migration"
    _put(tmp_path, sp.new_rel("run_config"))
    assert sp.path("run_config", tmp_path) == tmp_path / sp.new_rel("run_config")


@pytest.mark.covers("FR-01.11")
def test_a_file_that_does_not_move_is_unaffected(tmp_path, flipped):
    assert sp.path("events", tmp_path) == tmp_path / sp.legacy_rel("events")


@pytest.mark.covers("FR-01.11")
def test_path_for_write_creates_the_folder_and_path_does_not(tmp_path, flipped):
    assert sp.path("sync_config", tmp_path).parent.exists() is False
    target = sp.path_for_write("sync_config", tmp_path)
    assert target.parent.is_dir() and not target.exists()


@pytest.mark.covers("FR-01.11")
def test_path_for_write_off_creates_nothing_new_for_a_root_file(tmp_path):
    target = sp.path_for_write("sync_config", tmp_path)
    assert target == tmp_path / sp.legacy_rel("sync_config")
    assert not (tmp_path / ".shipwright" / "config").exists()


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("where", ["new", "root"])
def test_on_a_stub_in_the_wrong_place_keeps_its_r1_answer(tmp_path, flipped, where):
    from lib import shipwright_pointer as ptr  # noqa: PLC0415
    _put(tmp_path, sp.new_rel("sync_config") if where == "new" else sp.legacy_rel("run_config"), ptr.render("0.38.0"))
    if where == "new":
        with pytest.raises(Exception) as err:
            sp.path("sync_config", tmp_path)
        assert getattr(err.value, "code", None) == "stub_at_new_path"
    else:  # an edited stub (over the size cap) is still "pointer_edited", never "root_after_flip"
        _put(tmp_path, sp.legacy_rel("run_config"), ptr.render("0.38.0") + b" " * 600)
        with pytest.raises(Exception) as err:
            sp.path("run_config", tmp_path)
        assert getattr(err.value, "code", None) == "pointer_edited"


@pytest.mark.covers("FR-01.11")
def test_a_resolver_works_against_an_older_layout_file_while_the_switch_is_off(tmp_path, monkeypatch):
    seen = {}

    def old_locate(key, root, new_rel, legacy_rel, *, stub_capable, classify):  # no `flipped`: the R2 signature
        seen["called"] = True
        return Path(root) / legacy_rel

    monkeypatch.setattr(sp._LAYOUT, "locate", old_locate)
    assert sp.path("sync_config", tmp_path) == tmp_path / sp.legacy_rel("sync_config")
    assert seen["called"]


@pytest.mark.covers("FR-01.11")
def test_path_for_write_does_not_invent_a_missing_project_root(tmp_path, flipped):
    gone = tmp_path / "no-such-project"
    sp.path_for_write("sync_config", gone)
    assert not gone.exists()


@pytest.mark.covers("FR-01.11")
def test_the_switch_and_the_migration_gate_flip_together():
    from lib import root_files_gates as gates  # noqa: PLC0415
    assert sp.FLIPPED == (gates.FLIP_RELEASE is not None), "R3-4 must set FLIPPED and FLIP_RELEASE in one change"
