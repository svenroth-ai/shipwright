"""The shared eligibility evaluator (campaign dfp-binding, G12): a candidate may be removed only when nothing in the source, the tree or the locks says otherwise."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from conversion_binding_helpers import CONFTEST  # noqa: E402
from conversion_panel_helpers import CAND_A, DEFINITION, T, pytest_file, repo, view  # noqa: E402
from lib import conversion_eligibility as elig  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC110")
ID = f"{T}/test_cand_a.py::test_alone_a"


def _ev(root: Path, **kw) -> dict:
    return elig.evaluate(DEFINITION, view(root), **kw)["candidates"]


def test_an_unmarked_test_of_code_a_guard_test_also_reaches_is_eligible(tmp_path):
    got = _ev(repo(tmp_path))
    assert got[ID]["eligible"] and got[ID]["reasons"] == []


def test_the_last_test_of_a_module_is_not_eligible(tmp_path):
    root = repo(tmp_path)
    (tmp_path / T / "test_gate.py").unlink()
    got = _ev(root)
    assert not got[ID]["eligible"] and any("last test of lonely.py" in r for r in got[ID]["reasons"])


def test_two_candidates_cannot_empty_one_module_between_them(tmp_path):
    root = repo(tmp_path, {"test_cand_a.py": CAND_A, "test_cand_b.py": CAND_A.replace("test_alone_a", "test_alone_b")})
    (root / T / "test_gate.py").unlink()
    got = _ev(root)
    assert sorted(v["eligible"] for v in got.values()) == [False, True]   # exactly one may go: the first stays until the second is gone


@pytest.mark.parametrize("where, text", [
    ("workflow", ".github/workflows/ci.yml"), ("conftest", f"{T}/conftest.py"), ("scenario index", "docs/scenario_index.json")])
def test_a_test_named_by_a_workflow_conftest_or_scenario_index_is_not_eligible(tmp_path, where, text):
    root = repo(tmp_path, extra={text: "run: pytest plugins/acme/tests/test_cand_a.py\n" if text.endswith("yml") else '{"file": "test_cand_a.py"}' if text.endswith("json")
                                  else CONFTEST + "NAMED = 'test_cand_a.py'\n"})
    got = _ev(root)
    assert not got[ID]["eligible"] and any("named by" in r for r in got[ID]["reasons"]), where


def test_a_file_in_the_freeze_required_set_or_a_golden_lock_is_not_eligible(tmp_path):
    freeze = f'HARNESS = "{T}/test_cand_a.py"\nREQUIRED = (HARNESS, "x.py")\n'
    root = repo(tmp_path, extra={f"{T}/golden/test_trace_freeze.py": freeze})
    got = _ev(root)
    assert not got[ID]["eligible"] and any("frozen" in r for r in got[ID]["reasons"])
    lock = json.dumps({"files": {f"{T}/test_cand_a.py": "abc"}})
    root2 = repo(tmp_path / "two", extra={f"{T}/golden/golden.lock.json": lock})
    assert any("frozen" in r for r in _ev(root2)[ID]["reasons"])


def test_a_test_locked_by_a_promise_lock_is_not_eligible(tmp_path):
    root = repo(tmp_path, extra={f"{T}/golden/promise.lock.json": json.dumps({"tests": {ID: {"acs": ["FR-09.01/AC01"]}}})})
    assert any("promise lock" in r for r in _ev(root)[ID]["reasons"])


@pytest.mark.parametrize("body, needle", [
    # (a) an unmarked test that only reads a generic project file through __file__
    ("from pathlib import Path\nimport lonely\n\n\ndef test_alone_a():\n    assert lonely.lonely() == 2\n"
     "    assert 'x' in (Path(__file__).parents[1] / 'pyproject.toml').read_text()\n", "generic project file"),
    # (a) through a module-level path variable
    ("from pathlib import Path\nimport lonely\nROOT = Path(__file__).parents[1]\n\n\ndef test_alone_a():\n    assert lonely.lonely() == 2\n"
     "    assert (ROOT / 'README.md').exists()\n", "generic project file"),
    # (d) a glob over plugin source
    ("from pathlib import Path\nimport lonely\n\n\ndef test_alone_a():\n    assert lonely.lonely() == 2\n"
     "    assert list((Path(__file__).parents[1] / 'scripts').rglob('*.py'))\n", "globs over source"),
    # (e) an imported decorator on an unmarked test
    ("import lonely\nfrom lonely import wrap\n\n\n@wrap\ndef test_alone_a():\n    assert lonely.lonely() == 2\n", "imported decorator"),
])
def test_source_reads_and_imported_decorators_make_a_candidate_ineligible(tmp_path, body, needle):
    root = repo(tmp_path, {"test_cand_a.py": pytest_file(body, header="")},
                extra={"plugins/acme/scripts/lib/lonely.py": "def lonely():\n    return 2\n\n\ndef wrap(f):\n    return f\n"})
    got = _ev(root)
    assert not got[ID]["eligible"] and any(needle in r for r in got[ID]["reasons"])


def test_the_evaluator_works_the_class_out_from_the_source_not_from_stored_data(tmp_path):
    root = repo(tmp_path)
    (root / "binding.json").write_text(json.dumps({"tests": [{"id": ID, "class": "candidate"}]}))   # a stale file proves nothing
    (root / T / "test_cand_a.py").write_text(pytest_file('import pytest\n@pytest.mark.covers("FR-09.01/AC01")\ndef test_alone_a():\n    import lonely\n'), encoding="utf-8")
    assert ID not in _ev(root)   # it is bound now: no candidate, however an old file says


def test_a_time_out_makes_every_candidate_ineligible(tmp_path):
    ticks = iter(range(0, 10_000, 500))
    got = elig.evaluate(DEFINITION, view(repo(tmp_path)), time_bound=1, clock=lambda: next(ticks))["candidates"]
    assert all(not v["eligible"] for v in got.values())


def test_a_statically_skipped_marked_test_does_not_anchor_nor_count_as_another_test(tmp_path):
    """(b) ``unittest.skip`` on a marked test is a static skip: it covers nothing, so it does not keep a module tested."""
    skipped = ('import unittest\nimport pytest\n\n\n@unittest.skip("later")\n@pytest.mark.covers("FR-09.01/AC02")\ndef test_helper():\n'
               '    import lonely\n    assert lonely.lonely() == 2\n')
    root = repo(tmp_path, extra={f"{T}/test_bound2.py": skipped})
    (root / T / "test_gate.py").unlink()
    got = _ev(root)
    assert not got[ID]["eligible"] and any("last test of lonely.py" in r for r in got[ID]["reasons"])

def test_a_test_file_that_pins_the_skill_prose_is_not_eligible(tmp_path):
    got = elig.evaluate(DEFINITION, view(repo(tmp_path)), pinned=[f"{T}/test_cand_a.py"])["candidates"]
    assert not got[ID]["eligible"] and any("pins.json" in r for r in got[ID]["reasons"])