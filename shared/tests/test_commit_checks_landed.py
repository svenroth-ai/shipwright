"""`scripts/commit_checks.py landed` — only the line the squash merge puts on main (agent-docs K2).

The host rule is COMMIT_OR_PR_TITLE: several commits (merge commits counted) land under the PR
title, a single commit under its own subject.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from commit_checks_repo import REPO_ROOT, commit, commit_checks, git, init_repo, run_check  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.17/AC11")


def _topic(tmp_path: Path, *subjects: str, merge_main: bool = False) -> Path:
    repo = init_repo(tmp_path)
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "checkout", "-q", "-b", "topic")
    for subject in subjects:
        commit(repo, subject)
    if merge_main:
        git(repo, "checkout", "-q", "main")
        commit(repo, "a line on main nobody here wrote")
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(repo, "checkout", "-q", "topic")
        git(repo, "merge", "-q", "--no-ff", "-m", "Merge main into topic", "main")
    return repo


def _on_host(repo: Path, title: str, author: str = "someone") -> subprocess.CompletedProcess:
    """The host checks out its trial merge of the PR head into main."""
    git(repo, "checkout", "-q", "-B", "trial", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "trial merge", "topic")
    return run_check(repo, "landed", env={
        "GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request",
        "SHIPWRIGHT_PR_TITLE": title, "SHIPWRIGHT_PR_AUTHOR": author, "SHIPWRIGHT_PR_NUMBER": "12",
    })


def test_several_commits_land_under_the_title_so_the_commits_are_not_judged(tmp_path: Path) -> None:
    done = _on_host(_topic(tmp_path, "wip: one", "quick fix"), "feat(x): a title")
    assert done.returncode == 0, done.stderr


def test_a_bad_title_of_a_several_commit_pr_is_refused_with_the_repair(tmp_path: Path) -> None:
    done = _on_host(_topic(tmp_path, "feat: one", "fix: two"), "Some improvements")
    assert done.returncode == 1
    assert "Some improvements" in done.stderr
    for step in ("gh pr edit 12 --title", "gh pr close 12", "gh pr reopen 12"):
        assert step in done.stderr


@pytest.mark.parametrize(("subject", "title", "expected"), [
    ("wip: only work", "feat: fine", 0),
    ("feat: only work", "Some improvements", 1),
])
def test_a_merge_commit_counts_towards_the_several(tmp_path: Path, subject: str, title: str, expected: int) -> None:
    done = _on_host(_topic(tmp_path, subject, merge_main=True), title)
    assert done.returncode == expected, done.stderr


def test_a_single_commit_lands_under_its_own_subject(tmp_path: Path) -> None:
    done = _on_host(_topic(tmp_path, "feat: fine"), "Not conventional at all")
    assert done.returncode == 0, done.stderr


def test_a_bad_single_commit_is_refused_with_a_repair_that_rewrites_nothing(tmp_path: Path) -> None:
    done = _on_host(_topic(tmp_path, "quick fix"), "feat: fine")
    assert done.returncode == 1
    assert "quick fix" in done.stderr
    assert "gh pr edit 12 --title" in done.stderr and "git commit --allow-empty" in done.stderr
    assert "--force" not in done.stderr and "--no-verify" not in done.stderr


@pytest.mark.parametrize("title", ['Revert "feat: x"', 'Reapply "feat: x"', "Release v0.39.0", "feat!: x"])
def test_lines_that_may_stand_on_main_pass(tmp_path: Path, title: str) -> None:
    done = _on_host(_topic(tmp_path, "wip: a", "wip: b"), title)
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("line", ["fixup! feat: x", "squash! feat: x", "amend! feat: x", "Merge branch 'main'"])
def test_fold_away_markers_and_merge_subjects_never_land(tmp_path: Path, line: str) -> None:
    assert _on_host(_topic(tmp_path / "title", "wip: a", "wip: b"), line).returncode == 1
    assert _on_host(_topic(tmp_path / "single", line), "feat: fine").returncode == 1


@pytest.mark.parametrize("subjects", [("Bump a thing",), ("Bump a thing", "Bump another")])
def test_the_dependency_bot_is_recognised_by_the_pr_author(tmp_path: Path, subjects: tuple[str, ...]) -> None:
    done = _on_host(_topic(tmp_path, *subjects), "Bump the group", author="dependabot[bot]")
    assert done.returncode == 0, done.stderr


def test_a_title_cannot_issue_a_log_command(tmp_path: Path) -> None:
    done = _on_host(_topic(tmp_path, "wip: a", "wip: b"), "##[error]boom")
    assert done.returncode == 1 and "##[" not in done.stderr


def test_a_missing_title_or_an_unreadable_range_is_not_a_pass(tmp_path: Path) -> None:
    repo = _topic(tmp_path, "feat: a", "feat: b")
    ci = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request"}
    assert run_check(repo, "landed", env=ci).returncode == 2  # HEAD is not the trial merge
    assert _on_host(repo, "").returncode == 2


# --- on a developer machine (verify_local) -----------------------------------------------------


@pytest.fixture
def local(monkeypatch: pytest.MonkeyPatch):
    """Run `landed` in-process with a stand-in for `gh`; git itself stays real."""
    for key in list(os.environ):
        if key.startswith(("GIT_", "GITHUB_", "SHIPWRIGHT_PR_")):
            monkeypatch.delenv(key)
    real_run = subprocess.run

    def _local(repo: Path, answer=None, *, gh_installed: bool = True, returncode: int = 0) -> int:
        def fake_run(command, *args, **kwargs):
            if command[0] != "stand-in-gh":
                return real_run(command, *args, **kwargs)
            if isinstance(answer, Exception):
                raise answer
            text = answer if isinstance(answer, str) else json.dumps(answer)
            return subprocess.CompletedProcess(command, returncode, text, "")

        monkeypatch.chdir(repo)
        monkeypatch.setattr(commit_checks.subprocess, "run", fake_run)
        monkeypatch.setattr(commit_checks.shutil, "which", lambda _: "stand-in-gh" if gh_installed else None)
        return commit_checks.main(["landed"])

    return _local


def _pr(title: str, state: str = "OPEN", author: str = "someone") -> dict:
    return {"number": 7, "title": title, "state": state, "author": {"login": author}}


@pytest.mark.parametrize("case", [
    {"gh_installed": False},
    {"returncode": 1, "answer": ""},  # no pull request for the branch, or not signed in
    {"answer": "not json"},
    {"answer": subprocess.TimeoutExpired("gh", 30)},
    {"answer": _pr("Bad title", state="MERGED")},
])
def test_without_a_readable_open_pr_the_title_is_not_held_against_you(tmp_path: Path, local, capsys, case) -> None:
    assert local(_topic(tmp_path, "wip: a", "wip: b"), **case) == 0
    assert "not checked here" in capsys.readouterr().err


def test_locally_an_open_prs_title_is_checked(tmp_path: Path, local, capsys) -> None:
    repo = _topic(tmp_path, "feat: a", "feat: b")
    assert local(repo, _pr("feat: fine")) == 0
    assert local(repo, _pr("Bad title")) == 1
    assert "gh pr edit 7 --title" in capsys.readouterr().err
    assert local(repo, _pr("Bump it", author="app/dependabot")) == 0


def test_locally_a_single_commit_needs_no_gh(tmp_path: Path, local) -> None:
    assert local(_topic(tmp_path / "bad", "quick fix"), gh_installed=False) == 1
    assert local(_topic(tmp_path / "good", "feat: a"), gh_installed=False) == 0


def test_nothing_to_land_and_no_base(tmp_path: Path) -> None:
    empty = run_check(_topic(tmp_path / "empty"), "landed")
    assert empty.returncode == 0 and empty.stderr == ""  # no title is even looked for
    assert run_check(init_repo(tmp_path / "no-origin"), "landed").returncode == 2


# --- the workflow step -------------------------------------------------------------------------


def test_the_required_job_runs_the_check_with_the_payload_as_data() -> None:
    text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    job = workflow["jobs"]["python-checks"]
    step = next(s for s in job["steps"] if s.get("name") == "Conventional commit line on main (gate)")
    assert step["run"].strip() == "uv run scripts/commit_checks.py landed"
    assert step["env"] == {
        "SHIPWRIGHT_PR_TITLE": "${{ github.event.pull_request.title }}",
        "SHIPWRIGHT_PR_AUTHOR": "${{ github.event.pull_request.user.login }}",
        "SHIPWRIGHT_PR_NUMBER": "${{ github.event.pull_request.number }}",
    }
    assert step["if"] == "github.event_name == 'pull_request'"
    assert "continue-on-error" not in step
    assert job["steps"][0]["with"]["fetch-depth"] == 0
    assert "permissions" not in job and workflow["permissions"] == {"contents": "read"}
    triggers = workflow.get("on") or workflow[True]  # YAML 1.1 reads the key `on` as True
    assert triggers["pull_request"] == {"branches": ["main"]}
