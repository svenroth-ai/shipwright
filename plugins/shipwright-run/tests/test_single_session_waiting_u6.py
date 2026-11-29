"""U6 (campaign dfp-changelog-followups): the review items carried in from U4 and U5, once a waiting phase is reachable.

* The master's Stop banner offers "end the run as failed" as a command that really ends the run failed (``mark-phase-failed``);
  a ``recover-phase-task --force-status failed`` failed only the task and left the run in progress.
* The PR link carries no Markdown link character (``[ ] ( ) ! * '``) in its path, in the contract and in the hook's mirror.
* ``single-session-apply`` through the CLI refuses an ok result of the held dispatch with exit 2, ``held_for_outside_event``.
* An unreadable loop state refuses a result for a task whose phase may wait (``loop_state_unreadable``), like the waiting apply.
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from .test_single_session_waiting import (  # the helpers of U5's tests (they put scripts/lib on the path)
    PR, _apply, _cfg, _dispatch, _ok, _orchestrator, _run_to_changelog, _stop_banner, _wait, _waiting,
)
from single_session.result_contract import validate_phase_runner_result  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.01/AC39")


def _fail_line(banner: str) -> str:
    lines = [line.strip() for line in banner.splitlines() if "mark-phase-failed" in line]
    assert len(lines) == 1, banner
    return lines[0]


def test_the_stop_banner_command_ends_the_run_as_failed(tmp_project):
    _run_to_changelog(tmp_project)
    d, _ = _wait(tmp_project)
    line = _fail_line(_stop_banner(tmp_project))
    argv = shlex.split(line)
    assert argv[:2] == ["uv", "run"] and argv[3] == "mark-phase-failed", argv
    assert argv[4:6] == ["--project-root", str(tmp_project)], argv  # the command names the project: it works from any directory
    done = subprocess.run([sys.executable, *argv[2:]], capture_output=True, text=True, cwd=str(tmp_project.parent),
                          encoding="utf-8", timeout=120)  # the printed command, run as pasted (the interpreter for `uv run`)
    assert done.returncode == 0, done.stderr
    cfg = _cfg(tmp_project)
    task = next(t for t in cfg["phase_tasks"] if t["phaseTaskId"] == d["phaseTaskId"])
    assert cfg["status"] == "failed" and task["status"] == "failed"
    assert "PIPELINE FAILED" in _stop_banner(tmp_project)


def test_the_stop_banner_shows_no_command_for_an_id_that_is_not_a_plain_value(tmp_project):
    _run_to_changelog(tmp_project)
    d, _ = _wait(tmp_project)
    path = tmp_project / "shipwright_run_config.json"
    cfg = _cfg(tmp_project)
    task = next(t for t in cfg["phase_tasks"] if t["phaseTaskId"] == d["phaseTaskId"])
    task["claimedBySessionUuid"] = "x; rm -rf ~"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    banner = _stop_banner(tmp_project)
    assert "PIPELINE WAITING" in banner and "mark-phase-failed" not in banner and "rm -rf" not in banner
    assert "next release's changelog phase" in banner  # a closed PR: no re-run that cannot recover is offered
    task.pop("claimedBySessionUuid")  # the owner mark-phase-failed checks is the claim, never the pre-bound uuid
    path.write_text(json.dumps(cfg), encoding="utf-8")
    assert "mark-phase-failed" not in _stop_banner(tmp_project)


@pytest.mark.parametrize("tail", ["/[x](https://evil.example)", "/a)b", "/!x", "/a*b", "/it's"])
def test_the_pr_link_carries_no_markdown_link_character(tail):
    errors = validate_phase_runner_result({**_waiting(), "waiting": {"reason": "waiting_for_merge", "pr_url": PR + tail}})
    assert any("pr_url" in e for e in errors), errors
    assert validate_phase_runner_result({**_waiting(), "waiting": {"reason": "waiting_for_merge", "pr_url": PR + "/files?x=1#a"}}) == []


@pytest.mark.parametrize(("rel", "name"), [
    ("shipwright-run/scripts/hooks/master_stop_check.py", "_PR_URL_RE"),  # the Stop hook's stdlib mirror
    ("shipwright-changelog/scripts/lib/release_close.py", "PR_LINK"),  # the producer's own check of the link it hands over
])
def test_every_copy_of_the_link_pattern_is_the_contracts(rel, name):
    from single_session.result_contract import PR_URL_RE

    src = (Path(__file__).resolve().parents[2] / rel).read_text(encoding="utf-8")
    found = re.search(rf'{name} = re\.compile\(r"(.*?)"\s*\n\s*r"(.*?)"\)', src)
    assert found, f"{rel}: {name} is no longer two raw string fragments; update this test"
    assert found.group(1) + found.group(2) == PR_URL_RE.pattern, rel


def test_the_cli_refuses_an_ok_result_of_the_held_dispatch_with_exit_2(tmp_project):
    _run_to_changelog(tmp_project)
    d = _dispatch(tmp_project)
    waiting, ok = tmp_project / "waiting.json", tmp_project / "ok.json"
    waiting.write_text(json.dumps(_waiting()), encoding="utf-8")
    ok.write_text(json.dumps(_ok()), encoding="utf-8")
    args = ("single-session-apply", "--phase-task-id", d["phaseTaskId"], "--session-uuid", d["sessionUuid"], "--version", str(d["version"]))
    assert _orchestrator(tmp_project, *args, "--result-json", str(waiting)).returncode == 0
    refused = _orchestrator(tmp_project, *args, "--result-json", str(ok))
    assert refused.returncode == 2, (refused.stdout, refused.stderr)
    assert "held_for_outside_event" in refused.stdout + refused.stderr
    task = next(t for t in _cfg(tmp_project)["phase_tasks"] if t["phaseTaskId"] == d["phaseTaskId"])
    assert task["status"] == "in_progress"


def test_an_unreadable_loop_state_refuses_a_result_for_a_phase_that_may_wait(tmp_project):
    _run_to_changelog(tmp_project)
    d, _ = _wait(tmp_project)
    path = tmp_project / ".shipwright" / "run_loop_state.json"
    path.write_text("{not json", encoding="utf-8")
    refused = _apply(tmp_project, d, _ok())
    assert refused["ok"] is False and refused["reason"] == "loop_state_unreadable"
    task = next(t for t in _cfg(tmp_project)["phase_tasks"] if t["phaseTaskId"] == d["phaseTaskId"])
    assert task["status"] == "in_progress" and path.read_text(encoding="utf-8") == "{not json"


def test_an_unreadable_loop_state_refuses_an_ok_result_of_a_changelog_task_that_never_waited(tmp_project):
    """No hold can be read, so a changelog result is refused even when this dispatch never reported waiting (fail closed)."""
    _run_to_changelog(tmp_project)
    d = _dispatch(tmp_project)
    (tmp_project / ".shipwright" / "run_loop_state.json").write_text("{not json", encoding="utf-8")
    refused = _apply(tmp_project, d, _ok())
    assert refused["ok"] is False and refused["reason"] == "loop_state_unreadable", refused
    assert ".shipwright/run_loop_state.json" in refused["detail"] and "single-session-resume" in refused["detail"], refused


def test_the_banner_is_unchanged_for_a_run_without_a_hold(tmp_project):
    _run_to_changelog(tmp_project)
    _dispatch(tmp_project)
    banner = _stop_banner(tmp_project)
    assert "PIPELINE IN PROGRESS" in banner and "mark-phase-failed" not in banner


@pytest.mark.parametrize(("root", "orch"), [("C:/x$HOME/p", "C:/o/orchestrator.py"), ("C:/p", "C:/o`id`/orchestrator.py"),
                                            ("C:/p\"q", "C:/o/orchestrator.py"), ("C:/p!x", "C:/o/orchestrator.py"),
                                            ("C:/p%USERNAME%", "C:/o/orchestrator.py"), ("C:/p\rq", "C:/o/orchestrator.py"),
                                            ("C:/p", "C:/o/orchestrator\\"), ("C:/p", "C:/o/(x)/orchestrator.py")])
def test_no_command_is_printed_for_a_path_a_paste_would_expand(root, orch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "hooks"))
    import master_stop_check

    task = {"phaseTaskId": "ptk-1", "claimedBySessionUuid": "s-1", "version": 3}
    assert master_stop_check._format_fail_command(task, orch, Path(root)) is None
    assert f"--project-root \"{Path('C:/p')}\"" in master_stop_check._format_fail_command(task, "C:/o/orchestrator.py", Path("C:/p"))
