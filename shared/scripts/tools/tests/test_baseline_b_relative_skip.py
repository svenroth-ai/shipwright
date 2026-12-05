"""The baseline-b verifiers skip vendor folders BELOW the checkout only (a checkout under fixtures/ lost every file)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # shared/scripts/tools
sys.path.insert(0, str(Path(__file__).resolve().parent))

from verifiers import _baseline_b_paths as paths  # noqa: E402
from verifiers import _baseline_b_probes as probes  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")
NL = chr(10)


@pytest.mark.parametrize("above", ["fixtures", "node_modules", "site-packages"])
def test_a_checkout_under_a_skip_named_folder_still_has_its_production_files(tmp_path, above):
    tree = tmp_path / above / "repo"
    (tree / "shared" / "scripts").mkdir(parents=True)
    (tree / "shared" / "scripts" / "widget.py").write_text("X = 1", encoding="utf-8")
    (tree / "shared" / "scripts" / "fixtures").mkdir()
    (tree / "shared" / "scripts" / "fixtures" / "skipped.py").write_text("X = 2", encoding="utf-8")

    assert [p.name for p in probes._prod_files(tree)] == ["widget.py"]  # the nested fixtures/ is left out


def test_candidate_tests_of_a_checkout_under_fixtures_are_still_found(tmp_path):
    tree = tmp_path / "fixtures" / "repo"
    (tree / "shared" / "tests").mkdir(parents=True)
    (tree / "shared" / "tests" / "test_widget.py").write_text(
        NL.join(["import pytest", "@pytest.mark.covers('FR-01.09/AC02')", "def test_a():", "    widget = 1", ""]), encoding="utf-8")

    (tree / "shared" / "tests" / "fixtures").mkdir()
    (tree / "shared" / "tests" / "fixtures" / "test_widget_copy.py").write_text(
        NL.join(["import pytest", "@pytest.mark.covers('FR-01.09/AC02')", "def test_b():", "    widget = 2", ""]), encoding="utf-8")

    assert probes.candidate_tests(tree, {"file": "shared/scripts/widget.py"}) == {"shared/tests": ["shared/tests/test_widget.py"]}


@pytest.mark.parametrize("above", ["node_modules", ".venv"])
def test_import_owners_of_a_checkout_under_a_skip_named_folder_still_reads_the_shared_modules(tmp_path, above):
    tree = tmp_path / above / "repo"
    (tree / "shared" / "scripts" / "lib").mkdir(parents=True)
    (tree / "shared" / "scripts" / "lib" / "inner.py").write_text("X = 1", encoding="utf-8")
    (tree / "plugins" / "shipwright-compliance" / "scripts").mkdir(parents=True)
    (tree / "plugins" / "shipwright-compliance" / "scripts" / "a.py").write_text("from lib import inner", encoding="utf-8")
    (tree / "shared" / "scripts" / "lib" / above).mkdir()
    (tree / "shared" / "scripts" / "lib" / above / "vendored.py").write_text("X = 2", encoding="utf-8")  # nested: still left out

    reach = paths.import_owners(tree, {"shipwright-compliance": "FR-01.10"})
    assert reach["inner"] == {"FR-01.10"} and "vendored" not in reach
