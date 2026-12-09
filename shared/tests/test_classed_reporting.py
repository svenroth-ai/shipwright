"""Classed tests in the traceability output (S1c): real git, the real collector, the gate's own decision.

Red before S1c: ``test-traceability.json`` has no ``classed_tests`` and lists a declared-class test among the
untagged ones; there is no ratchet check on the set. One fixture feeds the F11 ratchet (which carries the gate's
honoured set) and the report, so a test classed in one must be classed in the other.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.verifiers import tag_binding_gate as gate
from tools.verifiers._classed_baseline import BASELINE_PATH
from tools.verifiers._layer_coverage_regen import _load_collector
from tools.verifiers.classed_set_ratchet import check_classed_set_ratchet

from shared.tests.test_tag_binding_infra_gate import RUN, _MARKED, _OLD, _catalog, _py_base, _repo

pytestmark = pytest.mark.covers("FR-01.11/AC150")

PROBE = "tests/test_a.py::test_probe"
REASON = "a harness probe that proves no product requirement"


def _baseline(*ids: str, retired: dict | None = None, moves: list | None = None) -> dict[str, str]:
    body = {"version": 1, "classed": {i: {"class": "infra", "reason": REASON} for i in ids},
            "moves": moves or [], "retired": retired or {}}
    return {BASELINE_PATH: json.dumps(body)}


def _report(root: Path) -> dict:
    """What ``generate_file`` writes, minus its evidence refresh: the collector's manifest of the working tree with
    the declared classes filed into it (the loader swaps the plugin's ``lib``/``tools`` for the shared ones)."""
    test_links = _load_collector()[0]
    manifest = test_links.build_manifest(root, test_roots=[root / "tests"], enumerate_untagged=True)
    return test_links.apply_classed(manifest, test_links.classed_tests(root, manifest))


def _honoured(root: Path, head: str) -> set[str]:
    return set(check_classed_set_ratchet(root, RUN, head).data["classed"])


def _all_requirement_tests(manifest: dict) -> set[str]:
    return {link["id"] for node in manifest["requirements"].values()
            for links in node["tests"].values() for link in links}


def test_a_classed_test_is_listed_under_its_class_and_under_no_requirement(tmp_path):
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py")}, {"tests/test_a.py": _OLD + _MARKED})
    manifest = _report(root)
    assert manifest["classed_tests"] == {"infra": [PROBE]}
    assert PROBE not in manifest["untagged_tests"]
    assert PROBE not in _all_requirement_tests(manifest)
    assert "tests/test_a.py::test_old" in manifest["untagged_tests"]  # an unclassed test stays where it was


def test_report_and_gate_class_the_same_tests_on_one_fixture(tmp_path):
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py")}, {"tests/test_a.py": _OLD + _MARKED})
    assert gate.check_test_tag_binding(root, RUN, head).ok is True
    assert _honoured(root, head) == set(_report(root)["classed_tests"]["infra"]) == {PROBE}


def test_a_catalog_entry_added_in_the_same_change_is_classed_by_neither(tmp_path):
    root, head = _repo(tmp_path, _py_base(), {"tests/test_a.py": _OLD + _MARKED, **_catalog("tests/test_a.py")})
    assert gate.check_test_tag_binding(root, RUN, head).ok is False
    manifest = _report(root)
    assert _honoured(root, head) == set() and "classed_tests" not in manifest
    assert PROBE in manifest["untagged_tests"]


def test_a_stand_in_correction_the_gate_refuses_is_not_reported_as_classed(tmp_path):
    tagged = '\n\nimport pytest\n\n\n@pytest.mark.covers("FR-02.01")\ndef test_probe():\n    assert True\n'
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py"), "tests/test_a.py": _OLD + tagged},
                       {"tests/test_a.py": _OLD + _MARKED})
    assert "no other linked test" in gate.check_test_tag_binding(root, RUN, head).detail
    manifest = _report(root)
    assert _honoured(root, head) == set() and "classed_tests" not in manifest
    assert PROBE in manifest["untagged_tests"]


def test_a_class_and_a_requirement_tag_together_are_classed_by_neither(tmp_path):
    both = _MARKED.replace('@pytest.mark.covers_none("infra")', '@pytest.mark.covers("FR-02.01")\n@pytest.mark.covers_none("infra")')
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py")}, {"tests/test_a.py": _OLD + both})
    assert _honoured(root, head) == set()
    assert "classed_tests" not in _report(root)


def test_removing_the_last_tagged_test_of_a_requirement_reports_it_uncovered(tmp_path):
    tagged = '\n\nimport pytest\n\n\n@pytest.mark.covers("FR-02.01")\ndef test_login():\n    assert True\n'
    test_links = _load_collector()[0]
    evidence = {"tests/test_a.py::test_login": {"status": "enabled", "executed": "pass"}}
    covered, _ = _repo(tmp_path / "a", {**_py_base(), "tests/test_a.py": _OLD + tagged}, {"tests/test_a.py": _OLD + tagged})
    uncovered, _ = _repo(tmp_path / "b", {**_py_base(), "tests/test_a.py": _OLD + tagged}, {"tests/test_a.py": _OLD})
    before = test_links.build_manifest(covered, test_roots=[covered / "tests"], evidence=evidence)
    after = test_links.build_manifest(uncovered, test_roots=[uncovered / "tests"], evidence=evidence)
    key = next(iter(before["requirements"]))
    assert before["requirements"][key]["coverage"]["unit"] == "ok"
    assert after["requirements"][key]["coverage"]["unit"] == "MISSING" and after["requirements"][key]["tests"] == {}


def test_a_requirement_whose_last_tagged_test_became_classed_is_uncovered_not_covered_by_the_class(tmp_path):
    tagged = '\n\nimport pytest\n\n\n@pytest.mark.covers("FR-02.01")\ndef test_probe():\n    assert True\n'
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py"), "tests/test_a.py": _OLD + tagged},
                       {"tests/test_a.py": _OLD + _MARKED})
    manifest = _report(root)
    key = next(iter(manifest["requirements"]))
    assert manifest["requirements"][key]["tests"] == {} and manifest["requirements"][key]["coverage"]["unit"] == "MISSING"


def test_a_repo_without_classes_emits_a_manifest_without_the_key(tmp_path):
    root, head = _repo(tmp_path, _py_base(), {"tests/test_a.py": _OLD + "\n\ndef test_new():\n    assert True\n"})
    assert "classed_tests" not in _report(root)


@pytest.mark.covers("FR-01.11/AC151")
def test_the_ratchet_passes_when_the_recorded_set_follows_the_honoured_set(tmp_path):
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py")},
                       {"tests/test_a.py": _OLD + _MARKED, **_baseline(PROBE)})
    result = check_classed_set_ratchet(root, RUN, head)
    assert result.detail and "1 classed test(s) at head" in result.detail
    assert result.ok is False and "newly classed" in result.detail  # a pure addition is shown to the operator


@pytest.mark.covers("FR-01.11/AC151")
def test_a_classed_test_missing_from_the_recorded_set_fails_the_ratchet(tmp_path):
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py")}, {"tests/test_a.py": _OLD + _MARKED})
    result = check_classed_set_ratchet(root, RUN, head)
    assert result.ok is False and f"{PROBE} is classed at head but is not in the recorded set" in result.detail


@pytest.mark.covers("FR-01.11/AC151")
def test_a_repo_with_no_classed_test_and_no_baseline_passes_silently(tmp_path):
    root, head = _repo(tmp_path, _py_base(), {"tests/test_a.py": _OLD + "\n\ndef test_new():\n    assert True\n"})
    result = check_classed_set_ratchet(root, RUN, head)
    assert result.ok is True and "no declared-class test" in result.detail


@pytest.mark.covers("FR-01.11/AC151")
def test_swapping_one_classed_test_for_another_fails_even_when_the_count_is_equal(tmp_path):
    two = _MARKED + '\n\n@pytest.mark.covers_none("infra")\ndef test_other():\n    assert True\n'
    other = "tests/test_a.py::test_other"
    base = {**_py_base(), **_catalog("tests/test_a.py"), "tests/test_a.py": _OLD + _MARKED, **_baseline(PROBE)}
    head = {"tests/test_a.py": (_OLD + two).replace('@pytest.mark.covers_none("infra")\ndef test_probe', "def test_probe"),
            **_baseline(other, retired={PROBE: {"reason": REASON}})}
    root, sha = _repo(tmp_path, base, head)
    result = check_classed_set_ratchet(root, RUN, sha)
    assert result.ok is False and "a swap keeps the number" in result.detail


@pytest.mark.covers("FR-01.11/AC151")
def test_a_rename_recorded_as_a_move_passes_and_an_unrecorded_one_fails(tmp_path):
    renamed = _MARKED.replace("test_probe", "test_probe_renamed")
    new = "tests/test_a.py::test_probe_renamed"
    base = {**_py_base(), **_catalog("tests/test_a.py"), "tests/test_a.py": _OLD + _MARKED, **_baseline(PROBE)}
    move = [{"from": PROBE, "to": new, "reason": "renamed with its subject"}]
    root, sha = _repo(tmp_path / "ok", base, {"tests/test_a.py": _OLD + renamed, **_baseline(new, moves=move)})
    good = check_classed_set_ratchet(root, RUN, sha)
    assert "recorded move" in good.detail and not good.detail.count("left the classed set without a record")
    root2, sha2 = _repo(tmp_path / "bad", base, {"tests/test_a.py": _OLD + renamed, **_baseline(new)})
    assert check_classed_set_ratchet(root2, RUN, sha2).ok is False


@pytest.mark.covers("FR-01.11/AC151")
def test_an_unrelated_replacement_labelled_as_a_move_fails(tmp_path):
    other = ('\n\nimport pytest\n\n\n@pytest.mark.covers_none("infra")\ndef test_unrelated():\n'
             '    assert sorted([3, 1, 2]) == [1, 2, 3]\n')
    new = "tests/test_a.py::test_unrelated"
    base = {**_py_base(), **_catalog("tests/test_a.py"), "tests/test_a.py": _OLD + _MARKED, **_baseline(PROBE)}
    move = [{"from": PROBE, "to": new, "reason": "pretends to be a rename"}]
    root, sha = _repo(tmp_path, base, {"tests/test_a.py": _OLD + other, **_baseline(new, moves=move)})
    result = check_classed_set_ratchet(root, RUN, sha)
    assert result.ok is False and "the test body differs" in result.detail


def test_a_missing_shipped_vocabulary_reports_nothing_classed_instead_of_stopping(tmp_path, monkeypatch, capsys):
    root, head = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py")}, {"tests/test_a.py": _OLD + _MARKED})
    entry = _load_collector()[0].classed_tests.__globals__["_load"]()  # the loader's own copy of the shared modules
    real = entry.load_vocabulary
    monkeypatch.setattr(entry, "load_vocabulary", lambda: real(tmp_path / "absent.json"))
    manifest = _report(root)
    assert "classed_tests" not in manifest and PROBE in manifest["untagged_tests"]
    assert "declared classes not reported" in capsys.readouterr().err
