"""The run harness moved into the shared testkit (G10a): its build helpers, collect (classify, evidence) and report parts behave as the external harness did.

Expected values come from running the same fixed inputs (``fixtures/fullrun/inputs.json``) through the original harness
once (``fixtures/fullrun/expected.json``); the tests run them through the moved ``fullrun_*`` modules.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_TESTS = Path(__file__).resolve().parent
_TESTKIT = _TESTS.parent / "testkit"
for _p in (str(_TESTS), str(_TESTKIT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _fullrun_equality as eq  # noqa: E402
import fullrun_agg  # noqa: E402
import fullrun_capture  # noqa: E402
import fullrun_classify  # noqa: E402
import fullrun_diff  # noqa: E402
import fullrun_env  # noqa: E402
import fullrun_evidence  # noqa: E402
import fullrun_prompts  # noqa: E402
import fullrun_tree  # noqa: E402
import runscenario  # noqa: E402

API = SimpleNamespace(
    policy_for=fullrun_capture.policy_for, inject=fullrun_capture.inject, write_env_sh=fullrun_env.write_env_sh,
    write_shims=fullrun_env.write_shims, shim_path=fullrun_env.SHIM, PROMPT=fullrun_prompts.PROMPT,
    PROMPT_SUB=fullrun_prompts.PROMPT_SUB, settings=fullrun_env.settings, classify=fullrun_classify.classify,
    parse_transcript=fullrun_classify.parse_transcript, model_commands=fullrun_classify.model_commands,
    synth_steps=fullrun_classify.synth_steps, write_diff=fullrun_diff.write_diff, evidence=fullrun_evidence.evidence,
    evidence_improvisations=fullrun_evidence.evidence_improvisations, timeline=fullrun_evidence.timeline,
    order_flags=fullrun_evidence.order_flags, summarize=fullrun_agg.summarize)


def _expected() -> dict:
    return json.loads((eq.FIXTURES / "expected.json").read_text(encoding="utf-8"))


def _same(got: dict, part: str) -> None:
    want = _expected()[part]
    assert sorted(got) == sorted(want)
    for key in want:
        assert eq.norm(got[key]) == want[key], f"{part}.{key} differs from the original harness"


@pytest.mark.covers("FR-01.27/AC97")
def test_build_part_equals_the_original(tmp_path):
    _same(eq.compute_build(API, tmp_path), "build")


@pytest.mark.covers("FR-01.27/AC97")
def test_collect_part_equals_the_original(tmp_path):
    _same(eq.compute_collect(API, tmp_path), "collect")


@pytest.mark.covers("FR-01.27/AC97")
def test_report_part_equals_the_original(tmp_path):
    _same(eq.compute_report(API, tmp_path), "report")


@pytest.mark.covers("FR-01.27/AC97")
def test_launch_stays_disabled():
    with pytest.raises(SystemExit) as stopped:
        runscenario.main(["launch", "--out", "x"])
    assert "launch is disabled" in str(stopped.value)


@pytest.mark.covers("FR-01.27/AC97")
def test_the_command_line_starts_from_another_directory(tmp_path):
    done = subprocess.run([sys.executable, str(_TESTKIT / "runscenario.py"), "collect", "--help"], cwd=str(tmp_path),
                          capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr
    assert "--transcript" in done.stdout


@pytest.mark.covers("FR-01.27/AC97")
def test_every_harness_file_stays_under_the_line_cap():
    files = sorted(_TESTKIT.glob("fullrun_*.py")) + [_TESTKIT / "runscenario.py", _TESTKIT / "gh_model_shim.py"]
    assert len(files) >= 11
    too_long = {f.name: n for f in files if (n := len(f.read_text(encoding="utf-8").splitlines())) > 300}
    assert not too_long, f"split the module, the cap is 300 lines: {too_long}"


@pytest.mark.covers("FR-01.27/AC97")
def test_build_refuses_a_run_directory_inside_the_repository(tmp_path, monkeypatch):
    monkeypatch.setattr(fullrun_tree, "WORK_ROOT", tmp_path / "home")
    repo = _TESTS.parent.parent
    with pytest.raises(SystemExit) as stopped:
        runscenario.main(["build", "S1", "--out", str(repo / "some-run"), "--repo", str(repo)])
    assert "inside the repository" in str(stopped.value)


@pytest.fixture
def isolated_imports():
    """The build puts the exported tree first on sys.path and imports its scenario modules: undo all of it afterwards."""
    before_modules, before_path = set(sys.modules), list(sys.path)
    yield
    sys.path[:] = before_path
    for name in set(sys.modules) - before_modules:
        sys.modules.pop(name, None)


@pytest.mark.covers("FR-01.27/AC97")
def test_build_then_collect_run_offline_through_the_command_line(tmp_path, monkeypatch, capsys, isolated_imports):
    repo, out, home = _TESTS.parent.parent, tmp_path / "rundir", tmp_path / "home"
    monkeypatch.setattr(fullrun_tree, "WORK_ROOT", home)
    monkeypatch.setattr(fullrun_tree, "warm_uv", lambda tree, tmp: None)  # no network; the repo is exported for real (git archive)
    runscenario.main(["list", "--repo", str(repo)])
    assert "scenarios_release" in capsys.readouterr().out
    runscenario.main(["build", "S1", "--out", str(out), "--repo", str(repo)])
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    assert Path(run["tree"]).parent == home and Path(sys.modules["golden"].__file__).resolve().is_relative_to(home)
    for name in ("env.sh", "prompt-sub.md", "ghbin/gh_model_shim.py"):
        assert (out / name).is_file(), name
    assert (out / "ghbin" / "gh_model_shim.py").resolve().as_posix() in (out / "ghbin" / "gh").read_text(encoding="utf-8")
    assert "Never read or write anything under" in (out / "prompt-sub.md").read_text(encoding="utf-8")
    seam = json.loads(run["env"]["SHIPWRIGHT_TEST_GH_ARGV_PREFIX"])
    assert Path(seam[1]).resolve() == (out / "ghbin" / "gh_model_shim.py").resolve() and seam[2] == "--via=seam"
    with pytest.raises(SystemExit) as nothing:
        runscenario.main(["collect", "--out", str(out)])
    assert "nothing to collect" in str(nothing.value)
    transcript = {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "uv run get_phase_context.py"}}]}}
    (out / "transcript.jsonl").write_text(json.dumps(transcript) + "\n", encoding="utf-8")
    runscenario.main(["collect", "--out", str(out)])
    assert "model run vs replay" in (out / "collected" / "diff.md").read_text(encoding="utf-8")
    assert json.loads((out / "collected" / "commands.json").read_text(encoding="utf-8"))[0]["keys"] == [["context", "prepare"]]
    (out / "transcript.jsonl").unlink()
    (out / "final.txt").write_text("OPERATOR-QUESTION [version]: v? | OPTIONS: a\nCMD: git status\nRUN-END\n", encoding="utf-8")
    runscenario.main(["collect", "--out", str(out)])
    assert "subagent run vs replay" in (out / "collected" / "diff.md").read_text(encoding="utf-8")
    (out / "final.txt").unlink()
    (out / "dry_steps.json").write_text(json.dumps([{"step": "prepare", "exit_code": 0, "output": {}}]), encoding="utf-8")
    capsys.readouterr()
    with pytest.raises(SystemExit) as differs:  # a differing dry trace is a harness problem: non-zero, after collected/ is written
        runscenario.main(["collect", "--out", str(out)])
    assert differs.value.code == 1 and "dry trace differs from the committed replay trace" in capsys.readouterr().out


@pytest.mark.covers("FR-01.27/AC97")
def test_build_refuses_paths_the_prompt_would_have_to_quote(tmp_path, monkeypatch):
    monkeypatch.setattr(fullrun_tree, "WORK_ROOT", tmp_path / "home")
    repo = _TESTS.parent.parent
    with pytest.raises(SystemExit) as stopped:
        runscenario.main(["build", "S1", "--out", str(tmp_path / "run dir"), "--repo", str(repo)])
    assert "whitespace" in str(stopped.value)


@pytest.mark.covers("FR-01.27/AC97")
def test_the_shell_shim_is_executable_where_the_mode_matters(tmp_path):
    ghbin = fullrun_env.write_shims(tmp_path, Path("/work/t-abc"))
    assert {p.name for p in ghbin.iterdir()} == {"gh", "gh.cmd", "gh_model_shim.py"}
    if os.name == "posix":
        assert (ghbin / "gh").stat().st_mode & 0o111


def _git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],
                   cwd=str(cwd), check=True, capture_output=True, env=env)


@pytest.mark.covers("FR-01.27/AC97")
def test_nothing_is_written_into_the_main_checkout_that_holds_the_worktree(tmp_path, monkeypatch):
    main, linked = tmp_path / "main", tmp_path / "main" / ".worktrees" / "unit"
    main.mkdir()
    _git(main, "init", "-q")
    (main / "f.txt").write_text("x", encoding="utf-8")
    _git(main, "add", "f.txt")
    _git(main, "commit", "-q", "-m", "init")
    _git(main, "worktree", "add", "-q", str(linked), "-b", "unit")
    monkeypatch.setattr(fullrun_tree, "WORK_ROOT", tmp_path / "home")
    monkeypatch.setattr(fullrun_tree, "warm_uv", lambda tree, tmp: None)
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "not-the-repo"))  # -C must still decide where the guard looks
    for out in (main / "runs" / "S1", linked / "runs" / "S1", main / ".worktrees" / "other" / "S1"):
        with pytest.raises(SystemExit) as stopped:
            runscenario.main(["build", "S1", "--out", str(out), "--repo", str(linked)])
        assert "inside the repository" in str(stopped.value)
    monkeypatch.setattr(fullrun_tree, "WORK_ROOT", main / "fullrun-home")
    for command in (["list", "--repo", str(linked)], ["build", "S1", "--out", str(tmp_path / "elsewhere"), "--repo", str(linked)]):
        with pytest.raises(SystemExit) as stopped:
            runscenario.main(command)
        assert "SHIPWRIGHT_FULLRUN_HOME" in str(stopped.value)
    assert not (main / "fullrun-home").exists() and not (tmp_path / "elsewhere").exists()
