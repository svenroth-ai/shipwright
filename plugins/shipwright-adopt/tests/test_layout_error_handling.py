"""R1e-2 (BRIEF 12.c, 12.e): the adopt checks meet two copies of a moving file and answer by their role.

A probe over a FOREIGN root treats the state as "a Shipwright project is there" (it must not abort the scan of
the other children); the pre-flight refuses an adoption; the validator reports it as a finding with exit 1.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[3] / "shared" / "testkit"))
import layout_states as ls  # noqa: E402

from checks import setup_adopt, validate_adoption  # noqa: E402
from lib.nested_project_detector import detect_nested_projects  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def _git(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "--allow-empty", "-m", "i", "-q"],
                   cwd=root, check=True)


def test_a_child_with_two_copies_is_a_marker_not_a_crash_of_the_scan(tmp_path):
    child = tmp_path / "webui"
    child.mkdir()
    ls.two_copies(child, "run_config")
    (tmp_path / "other").mkdir()
    found = {n["path"]: n for n in detect_nested_projects(tmp_path)}
    assert found["webui"]["reason"] == "separate-shipwright-project"
    assert "shipwright_run_config.json" in found["webui"]["markers"]


def test_a_child_with_an_unfinished_move_is_a_marker_too(tmp_path):
    child = tmp_path / "webui"
    child.mkdir()
    ls.unfinished_move(child)
    assert [n["reason"] for n in detect_nested_projects(tmp_path)] == ["separate-shipwright-project"]


def test_the_preflight_refuses_a_project_whose_run_config_is_in_two_places(tmp_path):
    _git(tmp_path)
    ls.two_copies(tmp_path, "run_config")
    report = setup_adopt.run_preflight(tmp_path, [])
    assert report["ok"] is False and any("already" in s for s in report["hard_stops"])


def test_the_preflight_lists_both_copies_of_an_existing_config_as_artifacts(tmp_path):
    _git(tmp_path)
    ls.two_copies(tmp_path, "sync_config")
    found = setup_adopt.run_preflight(tmp_path, [])["existing_artifacts"]
    assert "shipwright_sync_config.json" in found and ".shipwright/config/shipwright_sync_config.json" in found


def test_the_validator_reports_two_copies_as_a_finding_with_exit_1(tmp_path, monkeypatch, capsys):
    ls.two_copies(tmp_path, "build_config")
    monkeypatch.setattr(sys, "argv", ["validate_adoption", "--project-root", str(tmp_path)])
    assert validate_adoption.main() == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and "both_copies" in " ".join(out["errors"])


def test_the_event_seeder_refuses_two_sync_configs_instead_of_guessing_the_layout(tmp_path):
    from lib import event_seeder  # noqa: PLC0415
    ls.two_copies(tmp_path, "sync_config")
    with pytest.raises(SystemExit, match="both_copies"):
        event_seeder._drops_layout(tmp_path)


def test_generate_refuses_two_sync_configs_before_it_writes_anything(tmp_path):
    from tools.generate_adoption_artifacts import generate  # noqa: PLC0415
    root = tmp_path / "proj"
    root.mkdir()
    ls.two_copies(root, "sync_config")
    before = {q.relative_to(root).as_posix() for q in root.rglob("*") if q.is_file()}
    with pytest.raises(SystemExit, match="both_copies"):
        generate(root, snapshot_path=root / "s.json", enrichment_path=root / "e.json", routes_path=root / "r.json",
                 split_name="01-adopted", plugin_version="0.0.0", scope_override=None, profile_override=None,
                 write_sync=False, backfill_events=False)
    assert {q.relative_to(root).as_posix() for q in root.rglob("*") if q.is_file()} == before
