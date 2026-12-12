"""F0 diff-gated markers - the wiring (iterate-2026-11-29-f0-changelog-slow-git, FR-01.31/AC57).

The decision lives ON the unit, so every attempt, retry, resume and repro command sees it;
the runner-loaded pytest plugin really marks the listed files (a real pytest subprocess).
Config, matching and decisions: ``test_suite_gating.py``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.run_test_suite as run_mod  # noqa: E402
import scripts.tools.suite_gating as mod  # noqa: E402
from scripts.tools.suite_report import render_run_report, reproduce_command  # noqa: E402
from scripts.tools.suite_resume_state import unit_signature  # noqa: E402
from scripts.tools.suite_units import Unit  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.31/AC57")

GATE = mod.Gate("slow_git", ("shipwright-alpha",), ("plugins/shipwright-alpha/**",))


# --------------------------------------------------------------------------- the unit carries it
def _gated_unit():
    return Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests",
                markers=("-m", "not slow_git"),
                gate_payload=json.dumps({"slow_git": ["plugins/x/tests/test_a.py"]}))


def test_build_command_loads_the_plugin_before_the_marker_expression():
    cmd = run_mod.build_command(_gated_unit(), None)
    i = cmd.index("shipwright_f0_marks") - 1
    assert cmd[i:i + 4] == ["-p", "shipwright_f0_marks", "-m", "not slow_git"]
    # the failed-only retry passes extra_args; the gate must survive it
    retry = run_mod.build_command(_gated_unit(), None, extra_args=("--lf",))
    assert "shipwright_f0_marks" in retry and "not slow_git" in retry


def test_env_prepends_the_plugin_dir_and_keeps_an_existing_pythonpath(tmp_path):
    env = {"PYTHONPATH": "prior"}
    mod.apply_env(env, _gated_unit(), tmp_path)
    assert env["PYTHONPATH"] == str(mod.PLUGIN_DIR) + os.pathsep + "prior"
    assert json.loads(env[mod.MARKS_ENV])["marks"] == {"slow_git": ["plugins/x/tests/test_a.py"]}
    untouched = {}
    mod.apply_env(untouched, replace(_gated_unit(), gate_payload=""), tmp_path)
    assert untouched == {}


def test_the_resume_signature_changes_with_the_marked_file_set():
    unit = _gated_unit()
    other = replace(unit, gate_payload=json.dumps({"slow_git": ["plugins/x/tests/test_b.py"]}))
    assert unit_signature(unit) != unit_signature(other)
    plain = replace(unit, markers=(), gate_payload="")
    assert unit_signature(plain) != unit_signature(unit)


def test_the_repro_command_carries_the_env_it_cannot_run_without(tmp_path):
    env = mod.gate_env_vars(_gated_unit(), tmp_path)
    line = reproduce_command("plugins/shipwright-alpha", ["uv", "run", "pytest"], env)
    assert line.startswith("cd plugins/shipwright-alpha && env ")
    assert "SHIPWRIGHT_F0_MARKS=" in line and "PYTHONPATH=" in line
    assert reproduce_command(".", ["pytest"]) == "pytest"


def test_the_run_report_ends_with_what_was_deselected_and_why():
    (d,) = mod.decide([GATE], frozenset(), base="abc")
    result = run_mod.SuiteResult([], 0, 1.0, gates=(d,))
    assert any("SKIPPED locally" in line for line in render_run_report(result))


# --------------------------------------------------------------------------- the plugin, for real
def _run_plugin(tmp_path, env_value, *expr):
    unit_dir = tmp_path / "plugins" / "u"  # rootdir differs from the repo root on purpose
    tests = unit_dir / "tests"
    tests.mkdir(parents=True)
    (unit_dir / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\nmarkers = ["other: x"]\n', encoding="utf-8")
    (tests / "test_slow.py").write_text("def test_slow():\n    pass\n", encoding="utf-8")
    (tests / "test_fast.py").write_text(
        "import pytest\n\ndef test_fast():\n    pass\n\n"
        "@pytest.mark.other\ndef test_other():\n    pass\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["PYTHONPATH"] = str(mod.PLUGIN_DIR)
    if env_value is not None:
        env[mod.MARKS_ENV] = env_value
    return subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider",
         "-p", mod.PLUGIN_MODULE, *expr], cwd=unit_dir, env=env, capture_output=True,
        text=True, timeout=300)


def test_plugin_marks_listed_files_so_the_expression_deselects_them(tmp_path):
    value = json.dumps({"root": str(tmp_path),
                        "marks": {"slow_git": ["plugins/u/tests/test_slow.py"]}})
    done = _run_plugin(tmp_path, value, "-m", "(not other) and not slow_git", "-rA")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "1 passed, 2 deselected" in done.stdout
    assert "PASSED tests/test_fast.py::test_fast" in done.stdout
    assert "marked 1 test(s) slow_git" in done.stdout


def test_plugin_warns_when_a_listed_file_holds_no_collected_test(tmp_path):
    value = json.dumps({"root": str(tmp_path),
                        "marks": {"slow_git": ["plugins/u/tests/helper.py"]}})
    done = _run_plugin(tmp_path, value, "-m", "not slow_git")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "3 passed" in done.stdout and "WARNING marked 0 tests for 'slow_git'" in done.stdout


def _load_plugin():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "f0_marks_under_test", mod.PLUGIN_DIR / f"{mod.PLUGIN_MODULE}.py")
    plugin = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = plugin  # register before exec
    spec.loader.exec_module(plugin)
    return plugin


class _Lines:
    def __init__(self):
        self.lines = []

    def write_line(self, line):
        self.lines.append(line)


def test_xdist_counts_travel_from_the_workers_to_the_controller_summary():
    """Under -n only the controller prints and only workers collect: the counts ride
    xdist's workeroutput channel (sessionfinish -> testnodedown)."""
    from types import SimpleNamespace as NS
    plugin = _load_plugin()
    worker = NS(_shipwright_f0_marked={"slow_git": 7}, workeroutput={})
    plugin.pytest_sessionfinish(NS(config=worker))
    quiet = _Lines()
    plugin.pytest_terminal_summary(quiet, 0, worker)
    assert quiet.lines == []  # a worker never prints the summary
    controller = NS(_shipwright_f0_marked={"slow_git": 0})
    plugin.pytest_testnodedown(NS(config=controller, workeroutput=worker.workeroutput), None)
    plugin.pytest_testnodedown(NS(config=controller, workeroutput={}), None)  # died early
    shown = _Lines()
    plugin.pytest_terminal_summary(shown, 0, controller)
    assert shown.lines == ["shipwright_f0_marks: marked 7 test(s) slow_git"]
    stale = NS(_shipwright_f0_marked={"slow_git": 0})
    warned = _Lines()
    plugin.pytest_terminal_summary(warned, 0, stale)
    assert any("WARNING marked 0 tests for 'slow_git'" in line for line in warned.lines)


def test_plugin_refuses_a_missing_map_instead_of_marking_nothing(tmp_path):
    done = _run_plugin(tmp_path, None, "-m", "not slow_git")
    assert done.returncode == 4 and "SHIPWRIGHT_F0_MARKS" in done.stdout + done.stderr


@pytest.mark.covers("FR-01.31/AC68")
def test_the_plugin_directory_holds_only_the_plugin():
    # Only these runner-owned modules may be exposed on pytest's import path.
    names = {p.name for p in mod.PLUGIN_DIR.iterdir() if p.name != "__pycache__"}
    assert names == {f"{mod.PLUGIN_MODULE}.py", "shipwright_f0_inventory.py"}


def _staged_provenance(tmp_path, extra):
    import io
    from contextlib import redirect_stderr, redirect_stdout
    import scripts.tools.stage_f0_evidence as stage
    from scripts.lib import evidence_drop
    from scripts.tools.suite_retention import Retention
    root = tmp_path / "project"
    (root / "plugins" / "shipwright-x" / "tests").mkdir(parents=True)
    (root / "plugins" / "shipwright-x" / "pyproject.toml").write_text("", encoding="utf-8")
    retention = Retention(project_root=root, run_id="r1")
    retention.extra.update(extra)
    report = tmp_path / "r.xml"
    report.write_text("<testsuites/>", encoding="utf-8")
    retention.record(Unit(id="shipwright-x", cwd="plugins/shipwright-x", target="tests"),
                     report, "pass")
    retention.publish()
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        assert stage.main(["--project-root", str(root), "--run-id", "r1",
                           "--head-commit", "abc"]) == stage.EXIT_OK
    prov = evidence_drop.read_provenance(root)
    assert json.loads(out.getvalue())["diff_gated"] == [
        d["marker"] for d in prov.get("diff_gated_local", ())]  # the printed summary says it too
    return prov


def test_a_gated_run_is_staged_as_diff_gated_local_evidence(tmp_path):
    skipped = mod.GateDecision("slow_git", ("shipwright-x",), True, "no trigger", "abc")
    ran = mod.GateDecision("other", ("shipwright-x",), False, "trigger hit", "abc")
    prov = _staged_provenance(tmp_path, mod.manifest_extra([skipped, ran]))
    assert [d["marker"] for d in prov["diff_gated_local"]] == ["slow_git"]
    assert prov["reports"]["junit"]  # still valid evidence, just labelled


def test_a_run_whose_gates_all_ran_carries_no_label(tmp_path):
    ran = mod.GateDecision("slow_git", ("shipwright-x",), False, "trigger hit", "abc")
    assert "diff_gated_local" not in _staged_provenance(tmp_path, mod.manifest_extra([ran]))
