"""More conversion-tool checks (campaign dfp-generator, G5): commit-view parity, CI jobs, shared guards, strict register, anchors."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_coverage, conversion_pins  # noqa: E402
from lib.conversion_repo_view import ViewError, open_view  # noqa: E402
from lib.conversion_sections import parse_sections  # noqa: E402
from lib.conversion_weight import weight_inventory  # noqa: E402
from shared.tests.conversion_definition_helpers import _git  # noqa: E402
from shared.tests.conversion_tools_helpers import DEFINITION, build_repo  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC78")


@pytest.fixture
def repo(tmp_path):
    return build_repo(tmp_path)


def _view(repo):
    return open_view(repo)


def _by_name(rep):
    return {e["name"]: e for e in rep["entries"]}


def _committed(repo):
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")


@pytest.mark.covers("FR-01.11/AC79")
def test_the_weight_list_holds_gates_not_ordinary_tests(repo):
    rep = weight_inventory(DEFINITION, _view(repo))
    assert {e["kind"] for e in rep["entries"]} == {"hook", "verifier", "ci_job"}
    assert not any(e["source"].startswith(("plugins/acme/tests", "shared/tests")) for e in rep["entries"])   # test files are not on the list


def test_coverage_is_the_same_on_a_commit_view_as_on_the_working_tree(repo):
    _committed(repo)
    sha = _git(repo, "rev-parse", "HEAD")
    assert conversion_coverage.coverage(DEFINITION, open_view(repo, sha)) == conversion_coverage.coverage(DEFINITION, _view(repo))
    assert conversion_pins.seed(DEFINITION, open_view(repo, sha)) == conversion_pins.seed(DEFINITION, _view(repo))


@pytest.mark.covers("FR-01.11/AC79")
def test_ci_jobs_are_read_from_the_parsed_jobs_mapping_whatever_the_formatting(repo):
    ci = "name: ci\non:\n  push:\n  pull_request:\n    paths: [plugins/acme/**]\njobs:\n    'acme-tests':   # the plugin\n        runs-on: x\n        steps:\n            - run: pytest plugins/acme\n    lint:\n        runs-on: x\n"
    (repo / ".github/workflows/ci.yml").write_text(ci, encoding="utf-8")
    assert [e["name"] for e in weight_inventory(DEFINITION, _view(repo))["entries"] if e["kind"] == "ci_job"] == ["acme-tests"]
    (repo / ".github/workflows/ci.yml").write_text("name: ci\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no readable 'jobs'"):
        weight_inventory(DEFINITION, _view(repo))


@pytest.mark.covers("FR-01.11/AC79")
def test_a_plugin_local_guard_that_another_plugin_names_is_shared(repo):
    d = copy.deepcopy(DEFINITION)
    d["enforcement_sources"].append({"kind": "guard", "path": "plugins/acme/scripts/idle.py"})
    d["other_plugin_callers"] = ["plugins/other/skill.md"]
    (repo / "plugins/other").mkdir()
    (repo / "plugins/other/skill.md").write_text("runs idle.py before release\n", encoding="utf-8")
    guard = _by_name(weight_inventory(d, _view(repo)))["idle.py"]
    assert guard["shared"] and not guard["removable"]


@pytest.mark.covers("FR-01.11/AC79")
def test_a_malformed_constitution_register_is_an_error_not_a_silent_skip(repo):
    (repo / "shared/config/conventions.json").write_text('{"sections": {"constitution": {"rules": [{"id": "x", "mechanism": "a.py"}]}}}', encoding="utf-8")
    with pytest.raises(ValueError, match="constitution register"):
        weight_inventory(DEFINITION, _view(repo))


def test_a_literal_heading_that_looks_like_a_generated_suffix_gets_its_own_anchor():
    text = "# Setup\na\n# Setup\nb\n# Setup #2\nc\n"
    assert len({s["path"] for s in parse_sections(text)}) == 3


def test_nested_roots_report_one_test_once(repo, monkeypatch):
    _committed(repo)
    d = {**DEFINITION, "test_roots": ["shared/tests", "shared"]}
    monkeypatch.setattr(conversion_pins, "_run_root", lambda wt, root, files, timeout: ([("shared/tests/test_b.py", "t")], "ok"))
    assert conversion_pins.break_and_run(d, repo)["tests"] == 1


def test_a_failed_worktree_add_and_a_timeout_are_errors_the_cli_can_name(repo, monkeypatch):
    import subprocess

    with pytest.raises(ViewError, match="not available"):
        conversion_pins.break_and_run(DEFINITION, repo, commit="0" * 40)   # not a commit of this repository: named, exit 2 in the CLI
    _committed(repo)
    real_run = subprocess.run

    class Failed:
        returncode, stdout, stderr = 128, "", "fatal: path is locked"

    monkeypatch.setattr(conversion_pins.subprocess, "run", lambda cmd, **k: Failed() if "worktree" in cmd and "add" in cmd else real_run(cmd, **k))
    with pytest.raises(RuntimeError, match="worktree add failed"):
        conversion_pins.break_and_run(DEFINITION, repo)
    monkeypatch.setattr(conversion_pins.subprocess, "run", real_run)

    def slow(cmd, cwd, timeout):
        raise subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr(conversion_pins, "_run_tree", slow)
    with pytest.raises(RuntimeError, match="timed out"):
        conversion_pins.break_and_run(DEFINITION, repo, timeout=1)


def test_the_pytest_command_is_the_default_or_the_one_given(repo, monkeypatch):
    _committed(repo)
    seen = []

    class Done:
        returncode, stdout, stderr = 0, "", ""

    def fake_tree(cmd, cwd, timeout):
        seen.append(cmd)
        xml = next(a for a in cmd if a.startswith("--junitxml=")).split("=", 1)[1]
        Path(xml).write_text("<testsuite/>", encoding="utf-8")
        return Done()

    monkeypatch.setattr(conversion_pins, "_run_tree", fake_tree)
    conversion_pins.break_and_run(DEFINITION, repo, only_files=["shared/tests/test_b.py"])
    conversion_pins.break_and_run(DEFINITION, repo, only_files=["shared/tests/test_b.py"], pytest_cmd=["mypython", "-m", "pytest"])
    assert seen[0][:len(conversion_pins.DEFAULT_PYTEST_CMD)] == conversion_pins.DEFAULT_PYTEST_CMD
    assert seen[1][:3] == ["mypython", "-m", "pytest"] and "shared/tests/test_b.py" in seen[1]


def test_two_classes_with_one_method_name_stay_two_failures():
    xml = ('<testsuite><testcase classname="m.A" name="test_x" file="t.py"><failure/></testcase>'
           '<testcase classname="m.B" name="test_x" file="t.py"><failure/></testcase></testsuite>')
    assert len(set(conversion_pins.failures_from_junit(xml, "r"))) == 2


@pytest.mark.covers("FR-01.11/AC79")
def test_a_malformed_hooks_file_is_an_error_not_an_empty_list(repo):
    (repo / "plugins/acme/hooks/hooks.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        weight_inventory(DEFINITION, _view(repo))


@pytest.mark.covers("FR-01.11/AC79")
def test_a_required_check_is_found_by_the_name_github_reports_and_a_guard_directory_by_file_name(repo):
    ci = "name: ci\njobs:\n  acme-tests:\n    name: Acme checks\n    runs-on: x\n    steps:\n      - run: pytest plugins/acme\n"
    (repo / ".github/workflows/ci.yml").write_text(ci, encoding="utf-8")
    d = copy.deepcopy(DEFINITION)
    d["enforcement_sources"].append({"kind": "guard", "path": "plugins/acme/scripts", "match": "^idle"})
    by = _by_name(weight_inventory(d, _view(repo), required_checks={"Acme checks"}))
    assert by["acme-tests"]["anchors"] == ["required_check:Acme checks"]
    assert "idle.py" in by and "promised.py" not in by and "run.py" not in by


@pytest.mark.covers("FR-01.11/AC79")
def test_a_verifier_that_does_not_parse_is_an_error_and_a_hooks_match_narrows_the_list(repo):
    d = copy.deepcopy(DEFINITION)
    hooks = next(s for s in d["enforcement_sources"] if s["kind"] == "hooks")
    full = {e["name"] for e in weight_inventory(d, _view(repo))["entries"] if e["kind"] == "hook"}
    hooks["match"] = "zzz-no-such-command"
    assert not [e for e in weight_inventory(d, _view(repo))["entries"] if e["kind"] == "hook"] and full
    (repo / "shared/verifiers/acme_checks.py").write_text("def check_x(:\n", encoding="utf-8")
    with pytest.raises(ValueError, match="does not parse"):
        weight_inventory(DEFINITION, _view(repo))


def test_a_baseline_red_test_is_named_and_the_run_is_not_cut_short_by_a_configured_maxfail(repo, monkeypatch):
    _committed(repo)
    monkeypatch.setenv("SHIPWRIGHT_PROJECT_ROOT", "C:/live/project")
    seen = {}

    class Done:
        returncode, stdout, stderr = 0, "", ""

    def fake_tree(cmd, cwd, timeout):
        seen["cmd"] = cmd
        Path(next(a for a in cmd if a.startswith("--junitxml=")).split("=", 1)[1]).write_text("<testsuite/>", encoding="utf-8")
        return Done()

    monkeypatch.setattr(conversion_pins, "_run_tree", fake_tree)
    conversion_pins.break_and_run(DEFINITION, repo, only_files=["shared/tests/test_b.py"])
    assert "--maxfail=1000000" in seen["cmd"] and "--continue-on-collection-errors" in seen["cmd"]
    monkeypatch.setattr(conversion_pins, "_run_root", lambda wt, root, files, timeout: ([("shared/tests/test_b.py", "red")], "ok"))
    rep = conversion_pins.break_and_run(DEFINITION, repo, baseline=True)
    assert rep["baseline_failed"] == {"shared/tests/test_b.py": ["red"]} and rep["tests"] == 0


def test_the_pytest_environment_drops_live_project_pointers_but_keeps_the_held_slot(monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_PROJECT_ROOT", "C:/live")
    monkeypatch.setenv("SHIPWRIGHT_F0_LEASE_HELD", "1")
    seen = {}

    class P:
        pid, returncode = 1, 0

        def communicate(self, timeout=None):
            return b"", b""

    monkeypatch.setattr(conversion_pins.subprocess, "Popen", lambda cmd, **kw: seen.setdefault("env", kw["env"]) and P())
    conversion_pins._run_tree(["x"], Path("."), 1)
    assert "SHIPWRIGHT_PROJECT_ROOT" not in seen["env"] and seen["env"]["SHIPWRIGHT_F0_LEASE_HELD"] == "1"


def test_run_tree_decodes_the_bytes_itself_without_text_mode_arguments(monkeypatch):
    """The decoding moved out of Popen (its encoding/errors arguments trip a Python-3.6 compatibility rule): same result."""
    import sys
    done = conversion_pins._run_tree([sys.executable, "-c", r"import sys; sys.stdout.buffer.write(b'caf\xc3\xa9'); sys.stderr.buffer.write(b'\xff')"], Path("."), 60)
    assert done.returncode == 0 and done.stdout == "café" and done.stderr == "�"
    seen = {}

    class P:
        pid, returncode = 1, 0

        def communicate(self, timeout=None):
            return b"", b""

    monkeypatch.setattr(conversion_pins.subprocess, "Popen", lambda cmd, **kw: seen.update(kw) or P())
    conversion_pins._run_tree(["x"], Path("."), 1)
    assert not {"text", "encoding", "errors", "universal_newlines"} & set(seen)
