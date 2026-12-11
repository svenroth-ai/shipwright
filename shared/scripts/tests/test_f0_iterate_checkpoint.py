"""Use real Git worktrees; stub only the executor to inspect the test input commit."""
from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
RUN_ID = "iterate-2026-12-11-checkpoint-test"
pytestmark = pytest.mark.covers("FR-01.11/AC01")


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True,
    ).stdout.strip()


@pytest.fixture
def worktrees(tmp_path):
    main = tmp_path / "repo"
    main.mkdir()
    git(main, "init", "-q", "-b", "main")
    git(main, "config", "user.name", "F0 Test")
    git(main, "config", "user.email", "f0@example.invalid")
    git(main, "config", "commit.gpgsign", "false")
    git(main, "config", "core.hooksPath", str(main / ".git" / "hooks"))
    (main / "app.py").write_text("original = True\n", encoding="utf-8")
    (main / ".gitignore").write_text("/ignored.txt\n/.shipwright/\n", encoding="utf-8")
    git(main, "add", "--", "app.py", ".gitignore")
    git(main, "commit", "-qm", "base")
    worktree = tmp_path / "worktree"
    git(main, "worktree", "add", "-qb", "iterate/checkpoint-test", str(worktree))
    return main, worktree


@pytest.fixture
def tool(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO / "scripts"))
    f0 = importlib.import_module("f0")
    executions = []
    monkeypatch.setattr(f0.f0_wsl, "preflight", lambda **_: "WSL stubbed")

    def execute(a):
        executions.append((git(a.repo, "rev-parse", "HEAD"), a.full))
        return 0

    monkeypatch.setattr(f0, "native_run", execute)

    def run(repo, *options):
        monkeypatch.setattr(sys, "argv", ["f0.py", "--repo", str(repo), "--run-id", RUN_ID, *options])
        return f0.main()

    return run, executions


def test_exit_76_checkpoints_staged_work_before_retrying(worktrees, tool):
    main, repo = worktrees
    run, executions = tool
    base = git(main, "rev-parse", "HEAD")
    (repo / "app.py").unlink()
    (repo / "test_new.py").write_text("def test_new(): pass\n", encoding="utf-8")
    (repo / "ignored.txt").write_text("not for Git", encoding="utf-8")
    git(repo, "add", "--", "app.py", "test_new.py")

    assert run(repo, "--iterate-checkpoint", "--full") == 0
    checkpoint = git(repo, "rev-parse", "HEAD")
    assert checkpoint != base
    assert git(repo, "rev-parse", "HEAD^") == base == git(main, "rev-parse", "HEAD")
    assert git(repo, "diff", "--name-status", "HEAD^", "HEAD") == "D\tapp.py\nA\ttest_new.py"
    assert git(repo, "status", "--porcelain") == ""
    assert executions == [(checkpoint, True)]
    assert run(repo, "--iterate-checkpoint", "--full") == 0
    assert git(repo, "rev-parse", "HEAD") == checkpoint


def test_without_opt_in_exit_76_still_does_not_commit(worktrees, tool):
    _, repo = worktrees
    run, executions = tool
    (repo / "app.py").write_text("updated = True\n", encoding="utf-8")
    git(repo, "add", "--", "app.py")
    head = git(repo, "rev-parse", "HEAD")
    assert run(repo) == 76
    assert git(repo, "rev-parse", "HEAD") == head
    assert executions == []


@pytest.mark.parametrize("case", ["main", "non-iterate", "detached", "partial", "untracked", "operation", "secret", "hook"])
def test_refusal_preserves_head_index_and_worktree(worktrees, tool, case):
    main, iterate = worktrees
    repo = main if case == "main" else iterate
    run, executions = tool
    if case == "non-iterate":
        git(repo, "switch", "-qc", "feature/other")
    if case == "detached":
        git(repo, "switch", "-q", "--detach")
    if case == "operation":
        (Path(git(repo, "rev-parse", "--absolute-git-dir")) / "CHERRY_PICK_HEAD").write_text(
            git(repo, "rev-parse", "HEAD") + "\n", encoding="ascii",
        )
    if case == "secret":
        (repo / ".env.local").write_text("TOKEN=placeholder\n", encoding="utf-8")
        git(repo, "add", "--", ".env.local")
    if case == "hook":
        hook = main / ".git" / "hooks" / "pre-commit"
        hook.write_bytes(b"#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
    if case != "untracked":
        (repo / "app.py").write_text("staged = True\n", encoding="utf-8")
        git(repo, "add", "--", "app.py")
    if case == "partial":
        (repo / "app.py").write_text("unstaged = True\n", encoding="utf-8")
    if case == "untracked":
        (repo / "new.py").write_text("new = True\n", encoding="utf-8")
    head = git(repo, "rev-parse", "HEAD")
    index = git(repo, "write-tree")
    status = git(repo, "status", "--porcelain")

    assert run(repo, "--iterate-checkpoint") == 76
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "write-tree") == index
    assert git(repo, "status", "--porcelain") == status
    assert executions == []
