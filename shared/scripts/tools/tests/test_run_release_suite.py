"""The release suite runner on a throw-away git repo (intent-pyramid U8c: FR-01.10/AC25, the gate ``release.py prepare`` reads).

The tests inside the throw-away repo are tiny pytest files started with this interpreter (``pytest_cmd``), so no ``uv`` is needed;
the real command (``UV_PYTEST``) is exercised by the repository's own release-suite run, see the iterate evidence.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.tools import run_release_suite as rrs  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.10/AC25")

PY = (sys.executable, "-m", "pytest")
INTENT = ("---\nintent_version: 1\nproduct: Demo\n---\n\n## Key scenarios\n\n"
          "- SCN-03: You cut a release. [confirmed]\n- SCN-04: You adopt a repo. [confirmed]\n"
          "- SCN-14: You run overnight. [confirmed]\n")


def _config(**extra) -> dict:
    return {"max_scenarios": 2, "budget_minutes": 5, "max_hops": 3, "default_minutes": 3, "ignore_names": [],
            "minutes": {"SCN-03": 1.0, "SCN-04": 1.0}, "unbound": {"SCN-14": "hard to test"}, **extra}


def _git(root: Path, *args: str) -> None:
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t.invalid"}
    subprocess.run(["git", "-C", str(root), "-c", "commit.gpgsign=false", *args], check=True, capture_output=True,
                   env={**os.environ, **env})


def _repo(tmp_path: Path, tests: dict[str, str], config: dict | None = None) -> Path:
    files = {".shipwright/planning/intent.md": INTENT, rrs.CONFIG_REL: json.dumps(config or _config()), **tests}
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "init")
    return tmp_path


def _test(scn: str, body: str = "pass") -> str:
    return f'import pytest\npytestmark = pytest.mark.scenario("{scn}")\n\n\ndef test_it():\n    {body}\n'


def _run(root: Path, **kw) -> dict:
    return rrs.run_suite(root, root / rrs.CONFIG_REL, pytest_cmd=PY, **kw)


def test_every_bound_scenario_runs_green_in_id_order_and_the_unbound_ones_keep_their_reason(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-04"), "plugins/q/tests/test_b.py": _test("SCN-03")})
    answer = _run(root)
    assert answer["status"] == "passed" and answer["suite_version"] == rrs.SUITE_VERSION
    assert [s["scenario"] for s in answer["scenarios"]] == ["SCN-03", "SCN-04"] and answer["failed"] == []
    assert answer["unbound"] == {"SCN-14": "hard to test"} and "2 scenario(s) green" in answer["detail"]


def test_a_red_scenario_is_named_and_the_others_still_run(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03", "assert 1 == 2"), "plugins/q/tests/test_b.py": _test("SCN-04")})
    answer = _run(root)
    assert answer["status"] == "failed" and answer["failed"] == ["SCN-03"]
    assert [(s["scenario"], s["status"]) for s in answer["scenarios"]] == [("SCN-03", "failed"), ("SCN-04", "passed")]
    assert "SCN-03 (failed)" in answer["detail"] and "assert 1 == 2" in answer["scenarios"][0]["tail"]
    assert answer["scenarios"][0]["failed_roots"] == ["plugins/p/tests"]


def test_a_scenario_still_running_at_the_deadline_is_killed_and_is_red(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03", "import time; time.sleep(60)"),
                            "plugins/q/tests/test_b.py": _test("SCN-04")})
    started = time.monotonic()
    answer = _run(root, budget_minutes=0.05)  # 3 seconds
    assert time.monotonic() - started < 30  # the sleeping test did not hold the suite
    assert answer["status"] == "failed" and answer["failed"] == ["SCN-03", "SCN-04"]
    by = {s["scenario"]: s for s in answer["scenarios"]}
    assert by["SCN-03"]["status"] == "timeout" and "deadline" in by["SCN-03"]["tail"]
    assert by["SCN-04"]["status"] == "not_run" and "SCN-03 (timeout)" in answer["detail"]  # never started: not blamed as slow


def test_bindings_that_disagree_with_the_intent_make_the_suite_inconsistent_and_run_nothing(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03")})  # SCN-04 has neither a test nor a reason
    answer = _run(root)
    assert answer["status"] == "inconsistent" and answer["scenarios"] == [] and "SCN-04" in answer["detail"]


def test_two_runs_of_the_same_suite_give_the_same_statuses(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03"), "plugins/q/tests/test_b.py": _test("SCN-04")})
    shape = lambda a: (a["status"], [(s["scenario"], s["status"]) for s in a["scenarios"]], a["failed"])  # noqa: E731
    assert shape(_run(root)) == shape(_run(root))


def test_the_tests_run_without_secrets_and_with_gh_aimed_at_a_dead_host():
    env = rrs.offline_env({"PATH": "/bin", "GH_TOKEN": "x", "OPENROUTER_API_KEY": "y", "AWS_SECRET_ACCESS_KEY": "z",
                           "GITHUB_PAT": "p", "GIT_DIR": "/elsewhere", "HOME": "/h"})
    assert env["PATH"] == "/bin" and env["HOME"] == "/h"
    assert not {"GH_TOKEN", "OPENROUTER_API_KEY", "AWS_SECRET_ACCESS_KEY", "GITHUB_PAT", "GIT_DIR"} & set(env)
    assert env["GH_HOST"] == "gh.invalid" and env["GH_PROMPT_DISABLED"] == "1"


def test_the_tests_also_get_no_package_network_no_http_route_no_git_or_gh_login_and_no_caller_session():
    env = rrs.offline_env({"PATH": "/bin", "SSH_AUTH_SOCK": "/s", "SHIPWRIGHT_RUN_ID": "r", "SHIPWRIGHT_SESSION_ID": "s", "CLAUDE_PLUGIN_ROOT": "/c",
                           "CLAUDECODE": "1", "HTTPS_PROXY": "http://real:3128"})
    assert not {"SSH_AUTH_SOCK", "SHIPWRIGHT_RUN_ID", "SHIPWRIGHT_SESSION_ID", "CLAUDE_PLUGIN_ROOT", "CLAUDECODE"} & set(env)
    assert env["UV_OFFLINE"] == "1" and env["HTTPS_PROXY"] == env["https_proxy"] == "http://127.0.0.1:9"
    assert env["GIT_CONFIG_GLOBAL"] == env["GH_CONFIG_DIR"] == os.devnull and env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert "127.0.0.1" in env["NO_PROXY"]


def test_the_answer_says_which_tree_was_tested(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03")})
    answer = _run(root)
    assert len(answer["head"]) == 40 and answer["dirty"] is False
    (root / "stray.txt").write_text("x", encoding="utf-8")
    assert rrs.tree_state(root)["dirty"] is True


def test_the_budget_comes_from_the_config_and_falls_back_to_thirty_minutes(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03"), "plugins/q/tests/test_b.py": _test("SCN-04")},
                 _config(release_suite={"budget_minutes": 12}))
    assert rrs.budget_of(root / rrs.CONFIG_REL) == 12.0 and rrs.budget_of(tmp_path / "missing.json") == 30.0
    assert _run(root)["budget_minutes"] == 12.0


def _cli(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(Path(rrs.__file__)), "--project-root", str(root), "--json", *args],
                          capture_output=True, text=True, encoding="utf-8")


def test_a_project_without_the_config_is_not_applicable_and_exits_zero(tmp_path):
    proc = _cli(tmp_path)
    assert proc.returncode == 0 and json.loads(proc.stdout)["status"] == "not_applicable"


def test_only_names_a_scenario_without_a_test_is_a_usage_error(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03"), "plugins/q/tests/test_b.py": _test("SCN-04")})
    proc = _cli(root, "--only", "SCN-14")
    assert proc.returncode == 2 and "SCN-14" in proc.stderr


def test_the_real_repository_config_gives_the_suite_thirty_minutes_and_its_measured_minutes_fit_them():
    root = Path(__file__).resolve().parents[4]
    config = json.loads((root / rrs.CONFIG_REL).read_text(encoding="utf-8"))
    assert config["release_suite"]["budget_minutes"] == 30
    assert sum(config["minutes"].values()) < config["release_suite"]["budget_minutes"]


def test_the_real_repository_binds_the_pipeline_and_the_install_and_keeps_the_overnight_run_and_codex_unbound_with_reasons():
    root = Path(__file__).resolve().parents[4]
    config = json.loads((root / rrs.CONFIG_REL).read_text(encoding="utf-8"))
    assert {"SCN-02", "SCN-09"} <= set(config["minutes"]) and not {"SCN-02", "SCN-09"} & set(config["unbound"])
    assert config["unbound"]["SCN-14"].strip() and config["unbound"]["SCN-11"].strip()
    assert "SCN-14" not in config["minutes"] and "SCN-11" not in config["minutes"]


def test_a_scenario_whose_tests_are_all_skipped_is_not_green(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03", 'pytest.skip("no bash here")'), "plugins/q/tests/test_b.py": _test("SCN-04")})
    answer = _run(root)
    assert answer["status"] == "failed" and answer["failed"] == ["SCN-03"]
    assert "skipped" in answer["scenarios"][0]["tail"]


def test_a_suite_with_no_bound_scenario_is_red_not_green(tmp_path):
    config = _config(unbound={"SCN-03": "r", "SCN-04": "r", "SCN-14": "r"}, minutes={})
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": "def test_x():\n    pass\n"}, config)
    answer = _run(root)
    assert answer["status"] == "failed" and "empty release suite" in answer["detail"]


def test_a_budget_that_would_switch_the_deadline_off_falls_back_to_the_default(tmp_path):
    for bad in ("NaN", "-3", "0", "Infinity"):
        cfg = tmp_path / "c.json"
        cfg.write_text('{"release_suite": {"budget_minutes": %s}}' % bad, encoding="utf-8")
        assert rrs.budget_of(cfg) == rrs.DEFAULT_BUDGET_MINUTES


def test_a_grandchild_orphaned_before_the_kill_cannot_hold_the_suite_past_the_deadline(tmp_path):
    """The real case: the grandchild's parent has already exited, so a kill that walks the tree from the top never reaches it, and it
    keeps the output handle open. With pipes the read waits for it (25 s here); with files it returns at the deadline."""
    code = ("import subprocess, sys, time\n"
            "orphan = \"import time; time.sleep(25)\"\n"
            "subprocess.run([sys.executable, '-c', 'import subprocess, sys; subprocess.Popen([sys.executable, \"-c\", \"%s\"])' % orphan])\n"
            "time.sleep(120)\n")
    script = tmp_path / "spawn.py"
    script.write_text(code, encoding="utf-8")
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        rrs._run_limited([sys.executable, str(script)], tmp_path, dict(os.environ), 3)
    assert time.monotonic() - started < 15


def test_a_scenario_that_failed_stays_failed_when_the_deadline_passes_before_its_next_root(tmp_path, monkeypatch):
    runs = [{"root": "plugins/p/tests", "args": ["a"]}, {"root": "plugins/q/tests", "args": ["b"]}]
    real = time.monotonic
    jump = {"by": 0.0}

    def failing_root(argv, cwd, env, timeout):
        jump["by"] = 1000.0  # the suite deadline passes while the first root fails
        return subprocess.CompletedProcess(argv, 1, "1 failed", "")

    monkeypatch.setattr(rrs, "_run_limited", failing_root)
    monkeypatch.setattr(rrs.time, "monotonic", lambda: real() + jump["by"])
    row = rrs.run_scenario(tmp_path, "SCN-03", runs, real() + 60, {}, PY)
    assert row["status"] == "failed" and row["failed_roots"] == ["plugins/p/tests", "plugins/q/tests"]


_INI = '[tool.pytest.ini_options]\naddopts = "-m \'not slow\'"\nmarkers = ["slow: slow", "scenario: scenario"]\n'


def test_a_slow_marked_test_is_run_in_the_suite_and_a_red_one_makes_the_scenario_red(tmp_path):
    body = ('import pytest\npytestmark = pytest.mark.scenario("SCN-03")\n\n\n@pytest.mark.slow\ndef test_slow():\n    assert 1 == 2\n\n\n'
            'def test_fast():\n    pass\n')
    root = _repo(tmp_path, {"pyproject.toml": _INI, "plugins/p/tests/test_a.py": body, "plugins/q/tests/test_b.py": _test("SCN-04")})
    answer = _run(root)
    assert answer["failed"] == ["SCN-03"] and "assert 1 == 2" in answer["scenarios"][0]["tail"]  # the ini filter did not hide it


@pytest.mark.parametrize(("name", "decorated"), [("xfail", "@pytest.mark.xfail\ndef test_x():\n    assert 1 == 2\n"),
                                                  ("xpass", "@pytest.mark.xfail\ndef test_x():\n    pass\n"),
                                                  ("deselect", "def test_x():\n    pass\n\n\ndef test_keep():\n    pass\n")])
def test_tests_that_did_not_run_in_full_make_the_scenario_red(tmp_path, name, decorated):
    body = f'import pytest\npytestmark = pytest.mark.scenario("SCN-03")\n\n\n{decorated}'
    files = {"plugins/p/tests/test_a.py": body, "plugins/q/tests/test_b.py": _test("SCN-04")}
    if name == "deselect":  # a conftest that drops one test: exit 0 and "1 passed, 1 deselected", which only the summary check can turn red
        files["plugins/p/tests/conftest.py"] = ("def pytest_collection_modifyitems(config, items):\n"
                                                "    gone = [i for i in items if i.name == 'test_x']\n"
                                                "    config.hook.pytest_deselected(items=gone)\n    items[:] = [i for i in items if i not in gone]\n")
    root = _repo(tmp_path, files)
    answer = _run(root)
    assert answer["failed"] == ["SCN-03"] and name[:5] in answer["scenarios"][0]["tail"].replace("xpassed", "xpass")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1.0, 0.0, 1e6, 71000.1])
def test_an_unusable_budget_is_refused_not_run(tmp_path, bad):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03"), "plugins/q/tests/test_b.py": _test("SCN-04")})
    with pytest.raises(rrs.ConfigError):
        _run(root, budget_minutes=bad)


def test_the_cli_refuses_a_nan_budget_with_exit_two(tmp_path):
    root = _repo(tmp_path, {"plugins/p/tests/test_a.py": _test("SCN-03"), "plugins/q/tests/test_b.py": _test("SCN-04")})
    done = subprocess.run([sys.executable, str(Path(rrs.__file__)), "--project-root", str(root), "--budget-minutes", "nan"],
                          capture_output=True, text=True, check=False, timeout=60)
    assert done.returncode == 2 and "budget" in done.stderr