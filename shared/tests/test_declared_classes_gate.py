"""Declared classes end to end (S1b): real git, the real collector, a consumer repo with no ``shared/`` directory.

Red before S1b: there is no TS/JS marker, the catalog lives at ``shared/config/infra_test_paths.json``, and the
vocabulary does not exist. The catalog is read at the merge-base only; the shipped vocabulary from the plugin root.
"""

from __future__ import annotations

import json

import pytest

from lib import test_class_marks as marks
from tools.verifiers import tag_binding_gate as gate
from tools.verifiers._tag_binding_infra_pass import CATALOG_PATH, LEGACY_CATALOG_PATH

from shared.tests.test_tag_binding_infra_gate import RUN, _OLD, _MARKED, _py_base, _repo

pytestmark = pytest.mark.covers("FR-01.11/AC55")

TS_PATH = "e2e/flow.spec.ts"
TS_OLD = "test('old flow', async () => {\n  expect(1).toBe(1);\n});\n"
TS_NEW = "// @covers-none tooling\ntest('new flow', async () => {\n  expect(2).toBe(2);\n});\n"
LEGACY = json.dumps(["tests/test_a.py"])


def _cat(path: str, *classes: str) -> dict[str, str]:
    return {CATALOG_PATH: json.dumps({"version": 1, "files": {path: list(classes)}})}


def _ts_catalog(*classes: str) -> dict[str, str]:
    return {CATALOG_PATH: json.dumps({"version": 1, "files": {TS_PATH: list(classes or ["tooling"])}})}


def _ts_base(extra: dict[str, str] | None = None) -> dict[str, str]:
    return {**_py_base(), TS_PATH: TS_OLD, **(extra or {})}


def test_a_consumer_repo_without_shared_loads_the_vocabulary_from_the_plugin_root_and_the_catalog_from_config(tmp_path):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()), {TS_PATH: TS_OLD + "\n" + TS_NEW})
    assert not (root / "shared").exists()
    assert not (root / "shared" / "config" / "test_classes.json").exists()
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is True, result.detail
    assert "1 infrastructure-classed" in result.detail


@pytest.mark.covers("FR-01.11/AC149")
def test_a_ts_test_with_the_marker_and_a_base_catalog_entry_is_classed_not_untagged(tmp_path):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()), {TS_PATH: TS_OLD + "\n" + TS_NEW})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is True and "untagged-added" not in result.detail


def test_a_catalog_entry_added_with_its_test_in_the_same_change_grants_nothing_and_warns(tmp_path):
    root, head = _repo(tmp_path, _ts_base(), {TS_PATH: TS_OLD + "\n" + TS_NEW, **_ts_catalog()})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "untagged-added" in result.detail  # a warning alone never satisfies the gate
    assert "new in this change and grants nothing" in result.detail
    assert f"entries added now grant nothing: {TS_PATH}" in result.detail


def test_a_new_test_file_with_no_tag_and_no_catalog_entry_fails_untagged_added(tmp_path):
    root, head = _repo(tmp_path, _ts_base(), {"e2e/other.spec.ts": TS_OLD.replace("old flow", "other flow")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "untagged-added" in result.detail and "other flow" in result.detail


def test_a_marker_without_any_catalog_entry_keeps_untagged_added_and_says_why(tmp_path):
    root, head = _repo(tmp_path, _ts_base(), {TS_PATH: TS_OLD + "\n" + TS_NEW})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "untagged-added" in result.detail and "not in" in result.detail


def test_an_unknown_class_in_the_catalog_fails_the_check(tmp_path):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog("browser")), {TS_PATH: TS_OLD + "\n" + TS_NEW})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and result.detail.startswith("cannot enforce:") and "browser" in result.detail


def test_an_unknown_class_in_the_marker_fails_the_check(tmp_path):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()),
                       {TS_PATH: TS_OLD + "\n" + TS_NEW.replace("tooling", "browser")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "bad-infra-class" in result.detail and "not a shipped class" in result.detail


def test_a_class_the_catalog_does_not_allow_for_the_file_fails_the_check(tmp_path):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog("infra")), {TS_PATH: TS_OLD + "\n" + TS_NEW})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "bad-infra-class" in result.detail and "is not allowed for" in result.detail


def test_a_ts_test_with_a_tag_and_a_class_together_still_fires_bad_infra_class(tmp_path):
    both = "// @covers-none tooling\ntest('new flow', { tag: ['@FR-02.01'] }, async () => {\n  expect(2).toBe(2);\n});\n"
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()), {TS_PATH: TS_OLD + "\n" + both})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "bad-infra-class" in result.detail


def test_a_python_test_with_a_tag_and_a_class_together_still_fires_bad_infra_class(tmp_path):
    both = _MARKED.replace('@pytest.mark.covers_none("infra")',
                           '@pytest.mark.covers("FR-02.01/AC01")\n@pytest.mark.covers_none("infra")')
    root, head = _repo(tmp_path, {**_py_base(), **_cat("tests/test_a.py", "infra")}, {"tests/test_a.py": _OLD + both})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "bad-infra-class" in result.detail


def test_a_missing_vocabulary_in_the_installed_package_fails_hard(tmp_path, monkeypatch):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()), {TS_PATH: TS_OLD + "\n" + TS_NEW})
    monkeypatch.setattr(marks, "VOCAB_PATH", tmp_path / "no" / "test_classes.json")
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and not result.is_skipped
    assert result.detail.startswith("cannot enforce:") and "vocabulary" in result.detail


def test_a_malformed_vocabulary_in_the_installed_package_fails_hard(tmp_path, monkeypatch):
    bad = tmp_path / "test_classes.json"
    bad.write_text("{}", encoding="utf-8")
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()), {TS_PATH: TS_OLD + "\n" + TS_NEW})
    monkeypatch.setattr(marks, "VOCAB_PATH", bad)
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and result.detail.startswith("cannot enforce:")


def test_the_project_cannot_supply_or_override_the_vocabulary(tmp_path):
    forged = {"shared/config/test_classes.json": json.dumps(
        {"version": 1, "classes": {"browser": {"rule": "no-requirement-link"}}}),
        ".shipwright/config/test_classes.json": "{}"}
    root, head = _repo(tmp_path, _ts_base({**_ts_catalog("browser"), **forged}),
                       {TS_PATH: TS_OLD + "\n" + TS_NEW.replace("tooling", "browser")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "browser" in result.detail  # still not a shipped class


def test_the_migration_change_reads_the_legacy_catalog_as_its_base(tmp_path):
    """Merge-base: only the legacy list. Head: the new catalog, the legacy file gone."""
    root, head = _repo(tmp_path, {**_py_base(), LEGACY_CATALOG_PATH: LEGACY},
                       {"tests/test_a.py": _OLD + _MARKED, **_cat("tests/test_a.py", "infra"), LEGACY_CATALOG_PATH: None})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is True, result.detail
    assert "1 infrastructure-classed" in result.detail


def test_a_repo_that_keeps_only_the_legacy_file_gets_no_grant(tmp_path):
    root, head = _repo(tmp_path, {**_py_base(), LEGACY_CATALOG_PATH: LEGACY}, {"tests/test_a.py": _OLD + _MARKED})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "untagged-added" in result.detail and "1 infrastructure-classed" not in result.detail


def test_a_head_catalog_naming_a_refused_class_fails_so_it_never_reaches_main(tmp_path):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()), {TS_PATH: TS_OLD + "\n// edit\n", **_ts_catalog("browser")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and result.detail.startswith("cannot enforce:") and "browser" in result.detail


def test_after_the_migration_the_old_path_is_no_longer_consulted(tmp_path):
    """A stale entry in the old path grants nothing once the new path exists at the merge-base."""
    base = {**_py_base(), **_cat("tests/test_other.py", "infra"), LEGACY_CATALOG_PATH: LEGACY}
    root, head = _repo(tmp_path, base, {"tests/test_a.py": _OLD + _MARKED})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "untagged-added" in result.detail and "not in" in result.detail


def test_a_repo_with_no_catalog_at_its_merge_base_counts_as_empty(tmp_path):
    root, head = _repo(tmp_path, _py_base(), {"tests/test_a.py": _OLD + _MARKED})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "cannot enforce" not in result.detail


def test_a_catalog_entry_for_a_file_that_does_not_exist_at_head_warns(tmp_path):
    ghost = {CATALOG_PATH: json.dumps({"version": 1, "files": {TS_PATH: ["tooling"], "e2e/ghost.spec.ts": ["tooling"]}})}
    root, head = _repo(tmp_path, _ts_base(_ts_catalog()), {TS_PATH: TS_OLD + "\n// edit\n", **ghost})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert "e2e/ghost.spec.ts, which does not exist at head" in result.detail


def test_a_refused_class_already_in_the_merge_base_catalog_can_be_repaired_by_the_next_change(tmp_path):
    root, head = _repo(tmp_path, _ts_base(_ts_catalog("browser")),
                       {TS_PATH: TS_OLD + "\n" + TS_NEW, **_ts_catalog("tooling")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert not result.detail.startswith("cannot enforce:"), result.detail
    assert "refuses, so it grants nothing" in result.detail  # the base entry grants nothing and says so
    assert result.ok is False and "is not allowed for" in result.detail  # the same-change repair licenses nothing


def test_the_catalog_widening_warning_is_never_cut_by_other_warnings(tmp_path):
    strays = "".join(f"// @covers-none tooling\n\nconst x{i} = {i};\n" for i in range(15))
    root, head = _repo(tmp_path, _ts_base(), {TS_PATH: TS_OLD + "\n" + strays + TS_NEW, **_ts_catalog()})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.ok is False and "entries added now grant nothing" in result.detail
