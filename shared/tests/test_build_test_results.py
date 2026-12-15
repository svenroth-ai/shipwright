"""build_test_results.py: the F5 record comes from report files, never typed counts."""
from __future__ import annotations

import contextlib
import io
import json
import runpy
import subprocess
import sys
import types
from unittest import mock
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "build_test_results.py"
APPEND = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "append_iterate_entry.py"
RUN = "iterate-2026-12-15-demo"

JUNIT = (
    '<testsuite><testcase classname="shared.tests.test_a" name="test_one"/>'
    '<testcase classname="shared.tests.test_a" name="test_two[x]"/>'
    '<testcase classname="shared.tests.test_a" name="test_skip"><skipped/></testcase></testsuite>'
)


def run(root: Path, *args: str, tool: Path = TOOL):
    """Run a tool's __main__ IN-PROCESS (so diff coverage sees its lines); same shape as subprocess.run."""
    out, err, code = io.StringIO(), io.StringIO(), 0
    argv = [str(tool), "--project-root", str(root), *args]
    with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            runpy.run_path(str(tool), run_name="__main__")
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    return types.SimpleNamespace(returncode=code, stdout=out.getvalue(), stderr=err.getvalue())


@pytest.fixture
def project(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    ev = tmp_path / ".shipwright" / "compliance" / "evidence"
    ev.mkdir(parents=True)
    (ev / "junit-01.xml").write_text(JUNIT, encoding="utf-8")
    (ev / "_provenance.json").write_text(json.dumps(
        {"run_id": RUN, "head_commit": "abc", "reports": {"junit": [{"name": "junit-01.xml", "base": ""}]}}))
    return tmp_path


def ledger(tmp: Path, evidence: str = "shared/tests/test_a.py::test_one PASSED") -> Path:
    path = tmp / "ledger.json"
    path.write_text(json.dumps({"behaviors": [
        {"behavior": "x", "disposition": "tested", "evidence": evidence}]}))
    return path


def _file(root: Path) -> Path:
    found = [p for p in root.rglob("shipwright_test_results.json")]
    return found[0] if found else root / "shipwright_test_results.json"


def results(root: Path) -> dict:
    return json.loads(_file(root).read_text())


@pytest.mark.covers("FR-01.10/AC31")
def test_counts_come_from_the_report_and_the_record_is_stamped(project: Path):
    r = run(project, "--run-id", RUN, "--complexity", "small", "--ledger", str(ledger(project)))
    assert r.returncode == 0, r.stderr
    latest = results(project)["iterate_latest"]
    assert latest["unit"] == {"status": "passed", "passed": 2, "skipped": 1, "total": 3}
    assert latest["test_completeness"]["counts"] == {
        "testable": 1, "tested": 1, "untestable": 0, "untested_testable": 0}
    assert results(project)["source_state"]["run_id"] == RUN


@pytest.mark.covers("FR-01.10/AC31")
def test_foreign_provenance_fails_closed_and_writes_nothing(project: Path):
    r = run(project, "--run-id", "iterate-2026-12-15-other", "--complexity", "trivial")
    assert r.returncode == 1 and "no staged evidence" in r.stderr
    assert not _file(project).exists()


@pytest.mark.covers("FR-01.10/AC31")
def test_red_report_is_refused(project: Path):
    junit = project / ".shipwright/compliance/evidence/junit-01.xml"
    junit.write_text(JUNIT.replace('name="test_one"/>', 'name="test_one"><failure/></testcase>'))
    r = run(project, "--run-id", RUN, "--complexity", "trivial")
    assert r.returncode == 1 and "failing" in r.stderr


@pytest.mark.covers("FR-01.10/AC31")
def test_trivial_takes_the_default_row_but_small_needs_a_ledger(project: Path):
    assert run(project, "--run-id", RUN, "--complexity", "trivial").returncode == 0
    assert results(project)["iterate_latest"]["test_completeness"]["reason_code"] == "trivial-auto"
    r = run(project, "--run-id", RUN, "--complexity", "small")
    assert r.returncode == 1 and "--ledger" in r.stderr


@pytest.mark.covers("FR-01.10/AC31")
def test_cited_test_that_did_not_pass_is_refused(project: Path):
    led = ledger(project, "shared/tests/test_a.py::test_skip PASSED")
    r = run(project, "--run-id", RUN, "--complexity", "small", "--ledger", str(led))
    assert r.returncode == 1 and "test_skip" in r.stderr


@pytest.mark.covers("FR-01.10/AC31")
def test_medium_needs_surface_evidence_and_embeds_it(project: Path):
    led = ledger(project)
    args = ("--run-id", RUN, "--complexity", "medium", "--ledger", str(led))
    assert run(project, *args).returncode == 1
    runs = project / ".shipwright" / "runs" / RUN
    runs.mkdir(parents=True)
    (runs / "surface_verification.json").write_text(json.dumps(
        {"surface": "cli", "runner": "r", "exit_code": 0, "tests_run": 4}))
    assert run(project, *args).returncode == 0
    assert results(project)["iterate_latest"]["surface_verification"]["tests_run"] == 4
    (runs / "surface_verification.json").write_text(json.dumps(
        {"surface": "cli", "runner": "r", "exit_code": 0, "tests_run": 0}))
    assert run(project, *args).returncode == 1


@pytest.mark.covers("FR-01.10/AC31")
def test_other_top_level_keys_survive(project: Path):
    probe = run(project, "--run-id", RUN, "--complexity", "trivial")
    assert probe.returncode == 0
    target = _file(project)
    target.write_text(json.dumps({"coverage": {"total": 91.0}, "iterate_latest": {}}))
    assert run(project, "--run-id", RUN, "--complexity", "trivial").returncode == 0
    assert results(project)["coverage"] == {"total": 91.0}


@pytest.mark.covers("FR-01.10/AC31")
def test_append_entry_takes_the_blocks_from_the_record_and_refuses_typed_ones(project: Path):
    assert run(project, "--run-id", RUN, "--complexity", "trivial").returncode == 0
    entry = json.dumps({"type": "change", "complexity": "trivial", "branch": "b", "tests_passed": True,
                        "exemptions": {"count": 0, "items": []}, "risk_flags": []})
    typed = json.dumps({**json.loads(entry), "test_completeness": {"status": "n/a"}})
    bad = run(project, "--run-id", RUN, "--entry-json", typed, "--blocks-from-results", tool=APPEND)
    assert bad.returncode == 1 and "must not carry" in bad.stderr
    ok = run(project, "--run-id", RUN, "--entry-json", entry, "--blocks-from-results", tool=APPEND)
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout)["entry"]["test_completeness"]["reason_code"] == "trivial-auto"


@pytest.mark.covers("FR-01.10/AC31")
def test_mixed_case_disposition_cannot_skip_the_cited_test_check(project: Path):
    path = project / "ledger.json"
    path.write_text(json.dumps({"behaviors": [{"behavior": "x", "disposition": "Tested",
                                               "evidence": "shared/tests/test_a.py::test_skip PASSED"}]}))
    r = run(project, "--run-id", RUN, "--complexity", "small", "--ledger", str(path))
    assert r.returncode == 1 and "test_skip" in r.stderr
    ok = ledger(project)
    ok.write_text(ok.read_text().replace('"tested"', '"TESTED"'))
    assert run(project, "--run-id", RUN, "--complexity", "small", "--ledger", str(ok)).returncode == 0
    assert results(project)["iterate_latest"]["test_completeness"]["counts"]["tested"] == 1


@pytest.mark.covers("FR-01.10/AC31")
def test_vitest_and_playwright_reports_are_counted_and_malformed_counts_refused(project: Path):
    ev = project / ".shipwright/compliance/evidence"
    (ev / "vitest.json").write_text(json.dumps(
        {"numPassedTests": 5, "numFailedTests": 0, "numPendingTests": 1, "numTodoTests": 0}))
    (ev / "playwright.json").write_text(json.dumps(
        {"stats": {"expected": 3, "unexpected": 0, "skipped": 1, "flaky": 0}}))
    assert run(project, "--run-id", RUN, "--complexity", "trivial").returncode == 0
    latest = results(project)["iterate_latest"]
    assert latest["unit"] == {"status": "passed", "passed": 7, "skipped": 2, "total": 9}
    assert latest["e2e"]["status"] == "partial"
    (ev / "vitest.json").write_text(json.dumps({"numPassedTests": "five"}))
    r = run(project, "--run-id", RUN, "--complexity", "trivial")
    assert r.returncode == 1 and "non-negative integer" in r.stderr


@pytest.mark.covers("FR-01.10/AC31")
def test_an_unreadable_existing_record_is_never_replaced(project: Path):
    assert run(project, "--run-id", RUN, "--complexity", "trivial").returncode == 0
    target = _file(project)
    target.write_text("{not json")
    r = run(project, "--run-id", RUN, "--complexity", "trivial")
    assert r.returncode == 1 and "not replacing" in r.stderr
    assert target.read_text() == "{not json"


@pytest.mark.covers("FR-01.10/AC31")
def test_a_failing_stamp_rolls_the_record_back(project: Path, monkeypatch: pytest.MonkeyPatch):
    for p in (TOOL.parent, TOOL.parent.parent / "lib", TOOL.parent.parent):
        monkeypatch.syspath_prepend(str(p))
    import build_test_results as btr

    def boom(argv):
        raise RuntimeError("git unavailable")

    monkeypatch.setattr(btr.stamp_test_results, "main", boom)
    with pytest.raises(btr.BuildError, match="rolled back"):
        btr.write_record(project, RUN, {"run_id": RUN})
    assert not _file(project).exists()



@pytest.mark.covers("FR-01.10/AC31")
def test_bundle_f5c_takes_the_blocks_from_the_record_when_asked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(TOOL.parent.parent))
    monkeypatch.syspath_prepend(str(TOOL.parent.parent / "lib"))
    from tools.finalize_bundle_lib import f5c_argv

    argv = f5c_argv(tmp_path, RUN, {"type": "change", "complexity": "small", "blocks_from_results": True})
    assert "--blocks-from-results" in argv
    assert "blocks_from_results" not in json.loads(argv[argv.index("--entry-json") + 1])
    assert "--blocks-from-results" not in f5c_argv(tmp_path, RUN, {"type": "change"})
