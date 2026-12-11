"""Plugin conversion definition (campaign dfp-generator, G4): malformed sources, dangling links, the real registry."""

from __future__ import annotations

import json
import sys

import pytest

from shared.tests.conversion_definition_helpers import FIXTURES, GOOD, ROOT, _messages, _repo

sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib.conversion_definition import validate  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC77")


def test_the_real_registry_shape_is_matched():
    """The link check must fire on the real registry, not only on a fabricated shape."""
    reg = json.loads((ROOT / "shared" / "config" / "plugin_conversion.json").read_text(encoding="utf-8"))
    entry = next(p for p in reg["plugins"] if p["plugin"] == "shipwright-changelog")
    d = json.loads((FIXTURES / "changelog_p0.json").read_text(encoding="utf-8"))
    d.pop("base_commit")
    assert d["plugin"] == entry["plugin"] and d["skill_path"] == entry["skill"]
    assert not any("one of them is wrong" in p.message for p in validate(d, ROOT))
    d["skill_path"] = "plugins/shipwright-changelog/skills/changelog/references/first-actions.md"
    assert any("one of them is wrong" in p.message for p in validate(d, ROOT))


@pytest.mark.parametrize("cfg", [{"suite": {"ci_groups": None}}, {"suite": {"ci_groups": {"groups": {"g": {"roots": None}}}}},
                                 {"suite": {"ci_groups": {"groups": {"g": {"roots": [{"a": 1}]}}}}},
                                 {"suite": {"ci_groups": []}}, {"suite": {"ci_groups": {"groups": []}}}])
def test_a_malformed_test_config_is_a_problem_never_a_crash(tmp_path, cfg):
    assert "is malformed" in _messages(validate(GOOD, _repo(tmp_path, {"shipwright_test_config.json": json.dumps(cfg)})))


@pytest.mark.parametrize("cfg", [{"suite": []}, {"suite": {}}, {"other": 1}])
def test_a_test_config_without_ci_groups_is_skipped(tmp_path, cfg):
    assert validate(GOOD, _repo(tmp_path, {"shipwright_test_config.json": json.dumps(cfg)})) == []


@pytest.mark.parametrize("registry", [{"plugins": None}, {"plugins": {"a": 1}}, [], {"plugins": "x"}])
def test_a_malformed_registry_is_a_problem(tmp_path, registry):
    repo = _repo(tmp_path, {"shared/config/plugin_conversion.json": json.dumps(registry)})
    assert "no 'plugins' list" in _messages(validate(GOOD, repo))


def test_match_on_a_directory_narrows_by_file_name_and_must_find_one(tmp_path):   # G5: a directory source is allowed
    d = {**GOOD, "enforcement_sources": [{"kind": "hooks", "path": "tools/acme/skill", "match": "x"}]}
    assert "no file name in 'tools/acme/skill' matches 'x'" in _messages(validate(d, _repo(tmp_path)))


def test_a_dangling_link_inside_the_repository_is_no_evidence(tmp_path):
    repo = _repo(tmp_path)
    try:
        (repo / "tools/acme/dangling.py").symlink_to(repo / "tools/acme/deleted.py")
    except OSError:
        pytest.skip("symlinks are not available here")
    assert any("does not exist" in p.message for p in validate({**GOOD, "runtime_inputs": ["tools/acme/dangling.py"]}, repo))
