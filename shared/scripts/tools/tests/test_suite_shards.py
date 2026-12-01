"""Canonical F0 shared-test partition and attempt evidence."""

import json
import sys
from collections import Counter
from threading import Event
from pathlib import Path

import pytest
from defusedxml.ElementTree import parse

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.lib.ci_groups import partition
from scripts.tools import ci_test_groups, run_test_suite, suite_command
from scripts.tools.stage_f0_evidence import validated_junit_reports
from scripts.tools.suite_retention import Retention
from scripts.tools.suite_shards import configured_count, execute_shards, partition_shared
from scripts.tools.suite_units import PASS, SHARED_MARKERS, Unit

pytestmark = pytest.mark.covers("FR-01.11/AC68")


def _collection(tmp_path):
    names = [f"shared/tests/test_{i}.py" for i in range(5)]
    (tmp_path / "shared/tests").mkdir(parents=True)
    counts = {name: i + 1 for i, name in enumerate(names)}
    for name in names:
        (tmp_path / name).touch()
    return counts


def _write_inventory(args, counts):
    path = Path(args[args.index("--f0-inventory") + 1])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(counts), encoding="utf-8")


def test_local_parts_match_ci(tmp_path):
    counts = _collection(tmp_path)
    n = configured_count({"ci_groups": {"groups": {"shared-tests": {
        "roots": ["shared/tests"], "shards": 3}}}})
    assert n == 3
    assert partition_shared(counts, tmp_path, n) == tuple(map(tuple, partition(counts, n)))


@pytest.mark.parametrize("fault", ["empty-inventory", "missing", "empty", "wrong-file"])
def test_sparse_selection_refuses_invalid_evidence(tmp_path, fault):
    counts = dict(list(_collection(tmp_path).items())[:2]) if fault != "empty-inventory" else {}
    unit = Unit("shared/tests", ".", "shared/tests")
    calls = []

    def execute(part, _root, workers, destination, _timeout, _cancel, *, extra_args=()):
        calls.append((part.targets, workers, destination))
        if "--collect-only" in extra_args:
            _write_inventory(extra_args, counts)
        elif fault in ("empty", "wrong-file"):
            case = '<testcase classname="X" name="test_one" file="shared/tests/wrong.py"/>' if fault == "wrong-file" else ""
            (destination / "r.xml").write_text(f"<testsuite>{case}</testsuite>", encoding="utf-8")
        return 0, "pytest", 1, True, False, False

    rc, log, _, ran, *_ = execute_shards(execute, unit, tmp_path, 3, tmp_path, 10, None, count=3)
    assert rc == 2 and not ran
    assert len(calls) == (2 if counts else 1)
    assert ("Invalid unsplit evidence" if counts else "Invalid shared test inventory") in log


@pytest.mark.parametrize("fault", [None, "missing", "duplicate", "truncated", "short", "coverage", "red", "wrong-file", "test-failure", "invalid-red-with-infra"])
def test_only_complete_current_shards_yield_a_logical_report(tmp_path, fault):
    counts = _collection(tmp_path)
    unit = Unit("shared/tests", ".", "shared/tests", cov_file=str(tmp_path / ".coverage.shared"))
    unique_targets = []

    def run(part, root, workers, attempt, timeout, cancel, **kw):
        attempt.mkdir(parents=True)
        if "--collect-only" in kw["extra_args"]:
            _write_inventory(kw["extra_args"], counts)
            return 0, "", .01, True, False, False
        assert kw["extra_args"] == ("-o", "junit_family=xunit1")
        unique_targets.extend(part.targets)
        index = int(attempt.name.removeprefix("part"))
        if fault == "missing" and index == 0:
            return 0, "", .01, False, False, False
        if fault == "invalid-red-with-infra" and index == 1:
            return 4, "sibling failed to start", .01, False, False, False
        cases = [f'<testcase classname="{name}" name="{i}" file="{name}" />'
                 for name in part.targets for i in range(counts[name])]
        if fault == "short" and index == 0:
            cases.pop()
        if fault == "duplicate" and index == 0:
            cases[-1] = cases[0]
        if fault == "wrong-file" and index == 0:
            cases[0] = cases[0].replace(f'file="{part.targets[0]}"', 'file="shared/tests/not-assigned.py"')
        if fault in ("red", "test-failure") and not index:
            cases[0] = cases[0].replace(" />", "><failure /></testcase>")
        close = "" if fault in ("truncated", "invalid-red-with-infra") and not index else "</testsuite>"
        (attempt / "r.xml").write_text("<testsuite>" + "".join(cases) + close, encoding="utf-8")
        if fault != "coverage" or index != 0:
            Path(part.cov_file).write_bytes(b"current-part")
        rc = int(fault in ("test-failure", "invalid-red-with-infra") and index == 0)
        return rc, "", .01, True, False, False

    attempt = tmp_path / "attempt"
    result = execute_shards(run, unit, tmp_path, 2, attempt, 17, None, count=3)
    assert sorted(unique_targets) == sorted(counts)
    expected_rc = {None: 0, "test-failure": 1}.get(fault, 2)
    assert (result[0], (attempt / "r.xml").exists()) == (expected_rc, expected_rc != 2)
    assert len(list(tmp_path.glob(".coverage.shared.part*"))) == (3 if expected_rc == 0 else 0)
    if fault == "invalid-red-with-infra":
        assert "sibling failed to start" in result[1]
        assert "Invalid red evidence for part 1: unreadable shard JUnit report" in result[1]
        assert not (attempt / "failed-shards.xml").exists()


@pytest.mark.parametrize("case", ["normal", "deselect", "sparse", pytest.param("colon", marks=pytest.mark.skipif(
    sys.platform == "win32", reason="colon is not a Windows filename character"))])
def test_real_serial_shards_match_ci_and_stage_one_report(tmp_path, monkeypatch, case):
    counts = _collection(tmp_path)
    if case == "colon":
        counts["shared/tests/test_extra:portable_on_linux.py"] = 2
    elif case == "sparse":
        counts = dict(list(counts.items())[:2])
    ini = "[pytest]\nmarkers =\n    slow: slow test\n"
    if case == "deselect":
        ini += "addopts = --deselect=shared/tests/test_1.py::test_1\n"
    (tmp_path / "pytest.ini").write_text(ini, encoding="utf-8")
    for name, count in counts.items():
        (tmp_path / name).write_text(
            "import pytest\n@pytest.mark.slow\ndef test_excluded(): assert False\n"
            + "".join(f"def test_{i}(): pass\n" for i in range(count)), encoding="utf-8")
    marker = ci_test_groups.gating_marker(tmp_path, "shared/tests")
    pytest_argv = (sys.executable, "-m")
    monkeypatch.setattr(ci_test_groups, "UV", pytest_argv)
    monkeypatch.setattr(ci_test_groups, "SHARED_EXTRA", ())
    monkeypatch.setattr(suite_command, "UV_RUN", pytest_argv)
    ci_counts = ci_test_groups._collect(tmp_path, "shared/tests", marker)
    if case == "colon":
        assert set(counts) - set(ci_counts) == {"shared/tests/test_extra:portable_on_linux.py"}
    else:
        assert ci_counts == counts
    if case == "deselect":
        counts["shared/tests/test_1.py"] -= 1
    unit = Unit("shared/tests", ".", "shared/tests", markers=SHARED_MARKERS)
    executed = []

    def exec_part(part, root, workers, *args, **kw):
        assert workers is None, "the test-failure retry must stay serial"
        if part.targets:
            executed.append(list(part.targets))
        return run_test_suite._exec(part, root, workers, *args, **kw)

    # Use the installed pytest, without provisioning another uv environment.
    real_build = suite_command.build_command

    def build(*args):
        cmd = real_build(*args)
        return [*pytest_argv, *cmd[cmd.index("pytest", len(pytest_argv) + 4):]]

    monkeypatch.setattr(run_test_suite, "build_command", build)
    attempt = tmp_path / "serial"
    rc, log, *_ = execute_shards(exec_part, unit, tmp_path, 1, attempt, 20, None, count=3)
    assert rc == 0, log
    if case == "sparse":
        from types import SimpleNamespace

        from scripts.tools.suite_report import render_run_report
        from scripts.tools.suite_shards import SPARSE_NOTICE

        assert not executed and not list(attempt.glob("part*"))
        result = SimpleNamespace(seconds=1, unit_id=unit.id, outcome=PASS, race=False, output=log)
        summary = render_run_report(SimpleNamespace(results=[result], seconds=1, exit_code=0))
        assert any(SPARSE_NOTICE in line for line in summary)
    else:
        assert executed == partition(counts, 3)
    retained = Retention(tmp_path, "shard-proof")
    retained.record(unit, attempt / "r.xml", PASS)
    assert retained.publish() is not None
    _, reports = validated_junit_reports(tmp_path, "shard-proof")
    (_, report), = reports
    assert Counter(Path(case.attrib["file"]).as_posix()
                   for case in parse(report).iter("testcase")) == counts


@pytest.mark.covers("FR-01.11/AC08")
@pytest.mark.parametrize("case", ["green", "missing", "mixed", "interrupt"])
def test_infra_retry_that_exposes_a_test_failure_gets_serial_verdict(tmp_path, monkeypatch, case):
    counts = _collection(tmp_path)
    phases = []
    sibling_started = Event()

    def execute(unit, _root, workers, attempt, timeout, cancel, *, extra_args=(), **_kwargs):
        if "--collect-only" in extra_args:
            phases.append(attempt.parent.parent.name)
            _write_inventory(extra_args, counts)
            return 0, "", 0, False, False, False
        if not unit.targets:
            assert workers is None and attempt.parent.name == "m"
            phases.append("m")
            if case != "missing":
                attempt.mkdir(parents=True)
                (attempt / "r.xml").write_text(
                    '<testsuite><testcase classname="test_shared" name="test_serial" /></testsuite>',
                    encoding="utf-8")
            return 0, "", 0, case != "missing", False, False
        phase = attempt.parent.parent.name
        index = attempt.name
        if index == "part1" and (phase == "p" or case == "mixed"):
            return 4, "infra", 0, False, False, False
        if case == "interrupt" and phase == "s":
            if index == "part0":
                sibling_started.set()
                assert cancel.wait(3), "retry joined the sibling before setting cancellation"
                return 130, "cancelled", 0, False, False, True
            if index == "part1":
                assert sibling_started.wait(3)
                raise KeyboardInterrupt
        failure = index == "part0"
        attempt.mkdir(parents=True)
        cases = [f'<testcase classname="{file}" file="{file}" name="{i}">'
                 + ("<failure/>" if failure and not i else "") + "</testcase>"
                 for file in unit.targets for i in range(counts[file])]
        (attempt / "r.xml").write_text("<testsuite>" + "".join(cases) + "</testsuite>", encoding="utf-8")
        return int(failure), "test failure" if failure else "", 0, True, False, False

    monkeypatch.setattr(run_test_suite, "_exec", execute)
    monkeypatch.setattr(run_test_suite, "_retain_attempt_evidence", lambda *_a, **_kw: (None, None))
    config = run_test_suite.SuiteConfig(xdist={"shared/tests": 3}, shared_shards=3)
    def run():
        return run_test_suite.run_suite(tmp_path, config, budget_total=3, preflight=False,
                                       resume=False, admission=object(), run_id="mixed-retry")

    if case == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            run()
        assert phases == ["p", "s"]
        return
    result = run()
    assert phases == ["p", "s", "m"]
    unit, = result.results
    assert (result.exit_code == 0) == (case == "green")
    assert unit.race == (case == "green") and unit.retry_kind == "serial"
    archived = sorted(tmp_path.glob(".shipwright/runs/f0-evidence/published/*/attempts/*/*.xml"))
    assert {p.stem for p in archived} == {"initial", "infra-retry"}
    assert all(list(parse(p).iter("failure")) for p in archived)
    if case == "green":
        _, reports = validated_junit_reports(tmp_path, "mixed-retry")
        (_, report), = reports
        assert [c.get("name") for c in parse(report).iter("testcase")] == ["test_serial"]


@pytest.mark.parametrize("case", ["infra", "complete", "incomplete", "replaced", "skipped"])
def test_sparse_retry_requires_and_reports_authoritative_evidence(tmp_path, monkeypatch, case):
    from scripts.tools.suite_report import render_run_report
    from scripts.tools.suite_shards import SPARSE_NOTICE

    paths = list(_collection(tmp_path))[:2]
    collections, executions = [], []

    def execute(unit, _root, workers, attempt, _timeout, _cancel, *, extra_args=(), admission=None):
        assert workers is None and not unit.targets and admission is not None
        if "--collect-only" in extra_args:
            collections.append(attempt)
            if case == "infra" and len(collections) == 1:
                return 4, "original collection fault", 0, False, False, False
            _write_inventory(extra_args, dict.fromkeys(paths, 1))
            return 0, "", 0, True, False, False
        assert extra_args == ("-o", "junit_family=xunit1")
        executions.append(attempt)
        red = case != "infra" and len(executions) == 1
        selected = paths[1:] if case == "incomplete" and not red else paths
        identity = "new" if case == "replaced" and not red else "old"
        marker = "<failure/>" if red else "<skipped/>" if case == "skipped" else ""
        cases = [f'<testcase classname="X" name="test_{i}[{identity}]" file="{path}">'
                 + (marker if not i else "") + "</testcase>"
                 for i, path in enumerate(selected)]
        attempt.mkdir(parents=True, exist_ok=True)
        (attempt / "r.xml").write_text("<testsuite>" + "".join(cases) + "</testsuite>", encoding="utf-8")
        return int(red), "", 0, True, False, False

    monkeypatch.setattr(run_test_suite, "_exec", execute)
    monkeypatch.setattr(run_test_suite, "_retain_attempt_evidence", lambda *_a, **_kw: (None, None))
    config = run_test_suite.SuiteConfig(xdist={"shared/tests": 3}, shared_shards=3)
    result = run_test_suite.run_suite(tmp_path, config, budget_total=3, preflight=False,
                                     resume=False, admission=object(), run_id="sparse-retry")
    unit, = result.results
    assert len(collections) == (2 if case == "infra" else 1)
    if case in ("incomplete", "replaced", "skipped"):
        assert result.exit_code == 1 and "Invalid sparse serial retry evidence" in unit.output
        if case != "incomplete":
            assert "retry did not execute every previously failing test" in unit.output
    else:
        assert result.exit_code == 0
        assert unit.retry_kind == ("infra" if case == "infra" else "serial")
        if case == "infra":
            assert "original collection fault" in unit.output
        assert any(SPARSE_NOTICE in line for line in render_run_report(result) if line.startswith("  PASS"))
