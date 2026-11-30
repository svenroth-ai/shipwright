"""`check_ci_coverage_data_set.py` (iterate-2026-11-06-ci-parallel-jobs, re-derived from the
CI test-group map in iterate-2026-11-29-ci-parallel-groups).

Every test root is measured in a CI matrix leg and its `.cov-data/` reaches the gather job by
artifact. Nothing else notices a lost coverage file: combine_coverage reports ok on whatever
arrived and the diff-coverage gate is skipped when no coverage.xml exists.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.check_ci_coverage_data_set as mod  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parents[4]

_FULL = [".coverage.a", ".coverage.integration-tests",
         ".coverage.shared-tests.shard-1-of-2", ".coverage.shared-tests.shard-2-of-2"]


def _repo(tmp_path: Path, *, plugins: dict[str, bool], groups: dict | None = None) -> Path:
    """plugins: name -> has scripts/. Every plugin gets tests/; one map holds every root."""
    root = tmp_path / "repo"
    for d in ("shared/tests", "integration-tests"):
        (root / d).mkdir(parents=True)
    for name, scripts in plugins.items():
        (root / "plugins" / name / "tests").mkdir(parents=True)
        if scripts:
            (root / "plugins" / name / "scripts").mkdir()
    groups = groups or {
        "shared": {"roots": ["shared/tests"], "shards": 2},
        "rest": {"roots": ["integration-tests", *(f"plugins/{n}/tests" for n in plugins)]},
    }
    (root / "shipwright_test_config.json").write_text(
        json.dumps({"suite": {"ci_groups": {"groups": groups}}}), encoding="utf-8")
    return root


def _fill(root: Path, names: list[str]) -> Path:
    data = root / ".cov-data"
    data.mkdir(exist_ok=True)
    for n in names:
        (data / n).write_bytes(b"SQLite format 3\x00")
    return data


@pytest.mark.covers("FR-01.17/AC08")
def test_expected_set_follows_the_ci_group_map_not_a_hand_list(tmp_path):
    root = _repo(tmp_path, plugins={"a": True, "b": False})  # b: tests run, no scripts/ -> not measured
    assert mod.expected_files(root) == _FULL


@pytest.mark.covers("FR-01.17/AC02")
def test_complete_set_passes(tmp_path):
    root = _repo(tmp_path, plugins={"a": True})
    _fill(root, _FULL)
    assert mod.main(["--project-root", str(root)]) == 0


@pytest.mark.covers("FR-01.17/AC02")
@pytest.mark.parametrize("lost", _FULL)
def test_any_lost_file_fails_closed(tmp_path, lost, capsys):
    root = _repo(tmp_path, plugins={"a": True})
    _fill(root, [n for n in _FULL if n != lost])
    assert mod.main(["--project-root", str(root)]) == 1
    assert lost in capsys.readouterr().err


@pytest.mark.covers("FR-01.17/AC02")
def test_an_empty_file_counts_as_lost(tmp_path):
    root = _repo(tmp_path, plugins={"a": True})
    data = _fill(root, _FULL)
    (data / ".coverage.a").write_bytes(b"")
    assert mod.main(["--project-root", str(root)]) == 1


@pytest.mark.covers("FR-01.17/AC02")
def test_a_missing_data_dir_fails_instead_of_passing_vacuously(tmp_path):
    root = _repo(tmp_path, plugins={})
    assert mod.main(["--project-root", str(root)]) == 1


@pytest.mark.covers("FR-01.17/AC08")
def test_a_missing_map_is_an_error_not_an_empty_expected_set(tmp_path, capsys):
    root = _repo(tmp_path, plugins={})
    (root / "shipwright_test_config.json").write_text("{}", encoding="utf-8")
    assert mod.main(["--project-root", str(root)]) == 2
    assert "suite.ci_groups" in capsys.readouterr().err


@pytest.mark.covers("FR-01.17/AC08")
def test_a_plugin_label_combine_would_not_remap_is_refused(tmp_path, monkeypatch, capsys):
    """A plugin's data must land on plugins/<name>/scripts/, or coverage xml finds no source
    and the diff-coverage gate skips it green."""
    root = _repo(tmp_path, plugins={"a": True})
    _fill(root, _FULL)
    monkeypatch.setattr(mod.combine, "resolve_plugin_label", lambda label, project_root: None)
    assert mod.main(["--project-root", str(root)]) == 1
    assert ".coverage.a" in capsys.readouterr().err


@pytest.mark.covers("FR-01.17/AC08")
def test_this_repos_expected_set_covers_every_root_and_every_shard():
    names = mod.expected_files(_REPO_ROOT)
    assert ".coverage.integration-tests" in names
    assert ".coverage.shared-tests.shard-1-of-3" in names
    assert any(n.startswith(".coverage.shipwright-") for n in names)
    assert mod.unresolvable_plugin_labels(_REPO_ROOT) == []
