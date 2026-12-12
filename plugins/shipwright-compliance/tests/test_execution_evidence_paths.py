"""TT-EV real-world-join + robustness tests (review must-fixes).

Third test module (ADR-099 300-LOC cap) covering the fixes the delegated cascade +
CI bot surfaced: the Playwright multi-project false-green (MUST-FIX 1), path/id
normalization so real Vitest/pytest evidence actually joins (MUST-FIX 2), the CLI
path-traversal guard (MUST-FIX 3), pytest parametrization folding (SHOULD-FIX 4), and
the corrupt-report fail-closed skip (SHOULD-FIX 5). All fail-CLOSED.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent))

from scripts.lib.collectors._execution_evidence_io import _confined, read_playwright_cases, refresh_index  # noqa: E402
from scripts.lib.collectors.execution_evidence import build_index, read_playwright  # noqa: E402
from scripts.lib.collectors.test_links import build_manifest  # noqa: E402

_EV = _HERE / "fixtures" / "traceability" / "evidence"
_MULTIPROJECT_KEY = "e2e/checkout.spec.ts::completes checkout @FR-03.02"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --- MUST-FIX 1: Playwright multi-project pass must NOT mask a per-project fail ---

def test_multiproject_pass_does_not_mask_a_project_fail():
    out = read_playwright(_load(_EV / "playwright_multiproject.json"))
    # chromium passed + firefox failed -> the spec is FAIL (fail-closed), never pass.
    assert out[_MULTIPROJECT_KEY]["executed"] == "fail"


@pytest.mark.covers("FR-01.11/AC07")
def test_playwright_case_totals_keep_the_traceability_key_and_ignore_retry_multiplicity():
    data = _load(_EV / "playwright_multiproject.json")
    assert read_playwright_cases(data) == {_MULTIPROJECT_KEY: 1}
    for suite in data["suites"]:
        for spec in suite["specs"]:
            spec["tests"][1]["results"].append({"status": "passed"})
    assert read_playwright_cases(data) == {_MULTIPROJECT_KEY: 2}
    assert read_playwright(data)[_MULTIPROJECT_KEY]["executed"] == "pass"


def test_multiproject_fail_yields_coverage_missing(tmp_path):
    # End-to-end: the failing multi-project spec -> coverage.e2e = MISSING.
    (tmp_path / "spec.md").write_text(
        "# Spec\n## Functional Requirements\n| FR | Description | Priority | Layers |\n"
        "|----|-------------|----------|--------|\n| FR-03.02 | Checkout | Must | e2e |\n",
        encoding="utf-8",
    )
    e2e = tmp_path / "e2e"
    e2e.mkdir()
    (e2e / "checkout.spec.ts").write_text(
        "test('completes checkout @FR-03.02', () => {});\n", encoding="utf-8",
    )
    evidence = read_playwright(_load(_EV / "playwright_multiproject.json"))
    manifest = build_manifest(
        tmp_path, spec_files=[tmp_path / "spec.md"], test_roots=[tmp_path],
        evidence=evidence, enumerate_untagged=True,
    )
    fr = next(r for r in manifest["requirements"].values() if r["id"] == "FR-03.02")
    assert fr["coverage"]["e2e"] == "MISSING"
    assert fr["tests"]["e2e"][0]["executed"] == "fail"


# --- MUST-FIX 2: normalize runner-emitted paths to project-root-relative ids -----

def test_absolute_vitest_name_is_rebased_and_joins(tmp_path):
    # Vitest/Jest emit an ABSOLUTE testResults[].name; it must strip to a
    # project_root-relative id so it joins the collector's id (else silent all-MISSING).
    abs_file = (tmp_path / "unit" / "orders.test.ts").as_posix()
    data = {"testResults": [{"name": abs_file, "assertionResults": [
        {"title": "writes the order row", "status": "passed"},
    ]}]}
    index = build_index(vitest=data, root=tmp_path)
    assert "unit/orders.test.ts::writes the order row" in index["results"]


def test_pytest_junit_base_rebases_a_per_plugin_file(tmp_path):
    # A per-plugin pytest JUnit emits file="tests/test_x.py" relative to the plugin
    # dir; the caller-supplied base rebases it to the project-root-relative id.
    xml = '<testsuites><testsuite><testcase file="tests/test_x.py" name="test_x"/></testsuite></testsuites>'
    index = build_index(junit=xml, bases={"junit": "plugins/shipwright-compliance"})
    assert "plugins/shipwright-compliance/tests/test_x.py::test_x" in index["results"]


# --- SHOULD-FIX 4: pytest parametrization folds fail-closed to the function id ---

def test_parametrized_junit_folds_to_function_id_fail_closed():
    xml = (
        "<testsuites><testsuite>"
        '<testcase file="tests/t.py" name="test_p[case0]"/>'
        '<testcase file="tests/t.py" name="test_p[case1]"><failure/></testcase>'
        "</testsuite></testsuites>"
    )
    index = build_index(junit=xml)
    # both params bind to path::test_p; one failed -> fail (a passing param can't mask it).
    assert index["results"]["tests/t.py::test_p"]["executed"] == "fail"


# --- MUST-FIX 3 + SHOULD-FIX 5: CLI path confinement + corrupt-report skip -------

def test_confined_rejects_paths_outside_project_root(tmp_path):
    with pytest.raises(SystemExit):
        _confined("../escape.xml", tmp_path)                 # ..-traversal
    with pytest.raises(SystemExit):
        _confined(str(tmp_path.parent / "escape.xml"), tmp_path)  # absolute outside root
    (tmp_path / "ok.xml").write_text("x", encoding="utf-8")
    assert _confined("ok.xml", tmp_path).name == "ok.xml"    # in-root path still works


def test_corrupt_report_is_skipped_fail_closed(tmp_path):
    drop = tmp_path / ".shipwright" / "compliance" / "evidence"
    drop.mkdir(parents=True)
    (drop / "junit.xml").write_text(
        '<testsuites><testsuite><testcase file="t.py" name="a"/></testsuite></testsuites>',
        encoding="utf-8",
    )
    (drop / "playwright.json").write_text('{ "suites": [ TRUNCATED', encoding="utf-8")  # invalid JSON
    out = refresh_index(tmp_path)                            # must NOT crash the regen
    index = _load(out)
    assert index["results"]["t.py::a"]["executed"] == "pass"  # junit still ingested
    assert not any(k.startswith("e2e/") for k in index["results"])  # corrupt playwright skipped


@pytest.mark.covers("FR-01.11/AC07")
def test_read_junit_cases_counts_passing_cases_behind_each_folded_id():
    from scripts.lib.collectors._evidence_readers import read_junit_cases

    xml = (
        "<testsuites><testsuite>"
        '<testcase file="tests/t.py" name="test_p[a]"/>'
        '<testcase file="tests/t.py" name="test_p[b]"/>'
        '<testcase file="tests/t.py" name="test_p[c]"><failure/></testcase>'
        '<testcase file="tests/t.py" name="test_q"><skipped/></testcase>'
        '<testcase file="tests/t.py" name="test_r"/>'
        "</testsuite></testsuites>"
    )
    assert read_junit_cases(xml) == {"tests/t.py::test_p": 2, "tests/t.py::test_r": 1}


@pytest.mark.covers("FR-01.11/AC07")
def test_read_junit_cases_agrees_with_read_junit_on_classname_fallback_and_base():
    from scripts.lib.collectors._evidence_readers import read_junit, read_junit_cases

    xml = (
        "<testsuites><testsuite>"
        '<testcase classname="tests.test_a" name="test_x[a]"/>'
        '<testcase classname="tests.test_a.TestK" name="test_y[a]"/>'
        '<testcase classname="tests.test_a.TestK" name="test_y[b]"/>'
        "</testsuite></testsuites>"
    )
    passing = {tid for tid, e in read_junit(xml, base="plugins/x").items() if e["executed"] == "pass"}
    assert set(read_junit_cases(xml, base="plugins/x")) == passing
    assert read_junit_cases(xml, base="plugins/x")["plugins/x/tests/test_a.py::test_y"] == 2


@pytest.mark.covers("FR-01.11/AC07")
def test_read_junit_cases_counts_distinct_cases_not_repeated_rows():
    from scripts.lib.collectors._evidence_readers import read_junit_cases

    row = '<testcase classname="tests.test_a" name="test_x[a]"/>'
    other_class = '<testcase classname="tests.test_a.TestK" name="test_x[a]"/>'
    xml = f"<testsuites><testsuite>{row}{row}{other_class}</testsuite></testsuites>"
    # the repeated row is one case; the same name under another class is a second one
    assert read_junit_cases(xml) == {"tests/test_a.py::test_x": 2}


@pytest.mark.covers("FR-01.11/AC07")
def test_nested_brackets_in_a_param_id_fold_to_the_function_id():
    """pytest builds the id from the parameter VALUES, so a value that itself holds brackets
    (`branches: [main]`) yields `test_x[branches: [main]-main-True]`. The fold must reach the
    function id, or the join to a bound test reads it as never run."""
    from scripts.lib.collectors._evidence_readers import read_junit, read_junit_cases

    xml = (
        "<testsuites><testsuite>"
        '<testcase file="tests/t.py" name="test_x[branches: [main]-main-True]"/>'
        '<testcase file="tests/t.py" name="test_x[branches-ignore: [main]-main-False]"/>'
        '<testcase file="tests/t.py" name="test_y[a: [b]-1]"/>'
        '<testcase file="tests/t.py" name="test_y[c: [d]-2]"><failure/></testcase>'
        "</testsuite></testsuites>"
    )
    out = read_junit(xml)
    assert set(out) == {"tests/t.py::test_x", "tests/t.py::test_y"}
    assert out["tests/t.py::test_x"]["executed"] == "pass"
    assert out["tests/t.py::test_y"]["executed"] == "fail"  # one failing case never hides behind a passing one
    assert read_junit_cases(xml) == {"tests/t.py::test_x": 2, "tests/t.py::test_y": 1}


@pytest.mark.covers("FR-01.11/AC07")
def test_read_vitest_cases_counts_each_passing_assertion_behind_a_folded_title():
    from scripts.lib.collectors._evidence_readers import read_vitest, read_vitest_cases

    data = {"testResults": [{"name": "app/src/A.test.tsx", "assertionResults": [
        {"title": "renders", "status": "passed"},    # same title under two describe blocks:
        {"title": "renders", "status": "passed"},    # read_vitest folds them into ONE id
        {"title": "blurs", "status": "failed"},
        {"title": "skipme", "status": "pending"},
        {"title": "", "status": "passed"},
    ]}, {"name": "", "assertionResults": [{"title": "x", "status": "passed"}]}]}
    assert read_vitest_cases(data) == {"app/src/A.test.tsx::renders": 2}
    assert set(read_vitest_cases(data)) <= {tid for tid, e in read_vitest(data).items() if e["executed"] == "pass"}
