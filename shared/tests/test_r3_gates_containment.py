"""R3-3: what keeps the new place closed to the wrong writer or reader, and the two small resolver hardenings."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from lib import iterate_test_results as itr  # noqa: E402
from lib import phase_write_boundary as boundary  # noqa: E402
from lib import shipwright_paths as sp  # noqa: E402

CFG = ".shipwright/config/"


def _link(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except (OSError, NotImplementedError):
        if sys.platform == "win32" and target.is_dir():  # a junction needs no privilege and is followed by realpath
            import _winapi  # noqa: PLC0415
            _winapi.CreateJunction(str(target), str(link))
            return
        pytest.skip("symlinks are not available here")


@pytest.mark.covers("FR-01.11")
def test_a_phase_session_may_not_write_a_config_or_baseline_through_the_blanket_prefix():
    allowed = [".shipwright/", CFG + "shipwright_plan_config.json", "CHANGELOG-unreleased.d/"]
    changed = [CFG + "shipwright_plan_config.json", CFG + "shipwright_bloat_baseline.json", ".shipwright/planning/x.md"]
    assert boundary.find_boundary_violations(changed, allowed) == [CFG + "shipwright_bloat_baseline.json"]


@pytest.mark.covers("FR-01.11")
def test_the_config_folder_is_open_when_an_entry_names_the_folder():
    assert boundary.find_boundary_violations([CFG + "any.json"], [".shipwright/", CFG]) == []


def _gate_list(plugin: str, script: str, name: str) -> list[str]:
    """The plugin's own list, read in its own process (its ``lib`` package is not the shared one)."""
    import json  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    checks = Path(__file__).resolve().parents[2] / "plugins" / plugin / "scripts" / "checks"
    code = ("import importlib.util as u, json, sys; s = u.spec_from_file_location('g', sys.argv[1]); m = u.module_from_spec(s);"
            "sys.path[:0] = [sys.argv[4], sys.argv[2]]; s.loader.exec_module(m); print(json.dumps(list(getattr(m, sys.argv[3]))))")
    out = subprocess.run([sys.executable, "-c", code, str(checks / script), str(checks.parent), name, str(Path(__file__).resolve().parents[1] / 'scripts')],
                         capture_output=True, text=True, check=True, cwd=str(checks.parent))
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("plugin, script, name, own", [
    ("shipwright-plan", "check-plan-gates.py", "PLAN_ALLOWED_PREFIXES", ("run_config", "project_config", "plan_config")),
    ("shipwright-design", "check-design-gates.py", "DESIGN_ALLOWED_PREFIXES", ("run_config", "project_config")),
])
def test_the_real_gate_lists_let_a_session_write_its_own_config_and_nothing_else_there(plugin, script, name, own):
    allowed = _gate_list(plugin, script, name)
    for key in own:
        assert boundary.find_boundary_violations([sp.new_rel(key)], allowed) == [], key
    for key in ("bloat_baseline", "accepted_risks", "build_config", "known_failures", "ac_registry"):
        assert boundary.find_boundary_violations([sp.new_rel(key)], allowed) == [sp.new_rel(key)], key
    assert boundary.find_boundary_violations([".shipwright/config"], allowed) == [".shipwright/config"]  # the folder as a link


@pytest.mark.covers("FR-01.11")
def test_a_dangling_symlink_at_the_new_place_is_a_copy_not_absent(tmp_path):
    new = tmp_path / sp.new_rel("sync_config")
    new.parent.mkdir(parents=True)
    _link(new, tmp_path / "nowhere.json")
    assert sp.path("sync_config", tmp_path) == new


@pytest.mark.covers("FR-01.11")
def test_a_dangling_symlink_at_the_new_place_next_to_a_root_file_is_two_copies(tmp_path):
    new = tmp_path / sp.new_rel("sync_config")
    new.parent.mkdir(parents=True)
    _link(new, tmp_path / "nowhere.json")
    (tmp_path / sp.legacy_rel("sync_config")).write_text("{}", encoding="utf-8")
    with pytest.raises(Exception) as err:
        sp.path("sync_config", tmp_path)
    assert getattr(err.value, "code", None) == "both_copies"


@pytest.mark.covers("FR-01.11")
def test_ensure_parent_refuses_a_config_folder_that_is_a_symlink_out_of_the_project(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    project = tmp_path / "project"
    (project / ".shipwright").mkdir(parents=True)
    _link(project / ".shipwright" / "config", outside)
    with pytest.raises(OSError, match="symlink"):
        sp.ensure_parent(project / sp.new_rel("sync_config"), project)
    assert list(outside.iterdir()) == []


@pytest.mark.covers("FR-01.11")
def test_ensure_parent_accepts_a_config_folder_symlink_that_stays_inside(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / ".shipwright").mkdir()
    _link(tmp_path / ".shipwright" / "config", tmp_path / "real")
    sp.ensure_parent(tmp_path / sp.new_rel("sync_config"), tmp_path)


@pytest.mark.covers("FR-01.11")
def test_the_test_results_evidence_is_not_read_through_a_symlinked_config_folder(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / sp.name("test_results")).write_text("{}", encoding="utf-8")
    project = tmp_path / "project"
    (project / ".shipwright").mkdir(parents=True)
    _link(project / ".shipwright" / "config", outside)
    with pytest.raises(itr.EvidenceError, match="outside the project"):
        itr.read_current_evidence(project, "iterate-2026-12-03-x")


@pytest.mark.covers("FR-01.11")
def test_a_stale_root_dev_server_record_never_blocks_the_new_one_once_flipped(tmp_path, monkeypatch):
    for rel in (sp.new_rel("dev_server"), sp.legacy_rel("dev_server")):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{}", encoding="utf-8")
    with pytest.raises(Exception) as err:  # off: two copies stay an error
        sp.path("dev_server", tmp_path)
    assert getattr(err.value, "code", None) == "both_copies"
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(sp, "FLIPPED", True)
    assert sp.path("dev_server", tmp_path) == tmp_path / sp.new_rel("dev_server")


@pytest.mark.covers("FR-01.11")
def test_a_stub_next_to_its_copy_survives_one_failed_read(tmp_path, monkeypatch):
    from lib import shipwright_pointer as ptr  # noqa: PLC0415
    new, old = tmp_path / sp.new_rel("run_config"), tmp_path / sp.legacy_rel("run_config")
    new.parent.mkdir(parents=True)
    new.write_text("{}", encoding="utf-8")
    old.write_bytes(ptr.render("0.38.0"))
    real = sp._LAYOUT._verdict
    seen = {"old": 0}

    def flaky(p, classify):
        if Path(p) == old:
            seen["old"] += 1
            if seen["old"] == 2:  # the first read decides "stub or not" for the kind; the second is the retry before both_copies
                return "not_stub"
        return real(p, classify)

    # reads of the root file: 1 = the stub-capable kind (a read error there is the transient one), 2 = the retry
    monkeypatch.setattr(sp._LAYOUT, "_verdict", lambda p, c: "not_stub" if Path(p) == old and not seen.update(old=seen["old"] + 1) and seen["old"] == 1 else real(p, c))
    assert sp.path("run_config", tmp_path) == new
    assert seen["old"] == 2, "the retry read did not happen"


@pytest.mark.covers("FR-01.11")
def test_ensure_parent_refuses_a_dangling_leaf_link_out_of_the_project(tmp_path):
    project = tmp_path / "project"
    (project / ".shipwright" / "config").mkdir(parents=True)
    leaf = project / sp.new_rel("sync_config")
    _link_file(leaf, tmp_path / "outside.json")
    with pytest.raises(OSError, match="leaves the project"):
        sp.ensure_parent(leaf, project)


def _link_file(link: Path, target: Path) -> None:
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available here")
