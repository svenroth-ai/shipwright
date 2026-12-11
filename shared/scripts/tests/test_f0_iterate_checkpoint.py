"""Use real Git worktrees; stub only the executor to inspect the test input commit."""
from __future__ import annotations

import importlib
import json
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


def test_wsl_handoff_uses_the_checkpoint_commit(worktrees, tool, monkeypatch):
    main, repo = worktrees
    run, native_executions = tool
    (repo / "shared/scripts/tools").mkdir(parents=True)
    (repo / "shared/scripts/tools/run_test_suite.py").write_text("# fixture\n", encoding="utf-8")
    git(repo, "add", "--", "shared/scripts/tools/run_test_suite.py")
    wsl = sys.modules["f0_wsl"]
    handed_off = []

    def mirror(_name, _run, _token, sha, *_args):
        handed_off.append(sha)
        return subprocess.CompletedProcess([], 0, "HOME=/home/f0\n", "")

    monkeypatch.setattr(wsl, "preflight", lambda **_: None)
    monkeypatch.setattr(wsl, "wslconfig_note", lambda: "")
    monkeypatch.setattr(wsl, "reap_all", lambda: "")
    monkeypatch.setattr(wsl, "mirror_setup", mirror)
    monkeypatch.setattr(wsl, "wsl", lambda *_args, **_kw: subprocess.CompletedProcess([], 0))
    monkeypatch.setattr(wsl, "collect_back", lambda *_args: ([], []))
    monkeypatch.setattr(wsl, "copy_back", lambda *_args: ([], []))
    monkeypatch.setattr(wsl, "rewrite_paths", lambda *_args: [])
    monkeypatch.setattr(wsl, "reap_one", lambda *_args: True)

    assert run(repo, "--iterate-checkpoint", "--full") == 0
    checkpoint = git(repo, "rev-parse", "HEAD")
    receipt = main / ".shipwright" / "runs" / "f0-wsl" / f"{RUN_ID}.json"
    assert handed_off == [checkpoint]
    assert json.loads(receipt.read_text(encoding="utf-8"))["certified_commit"] == checkpoint
    assert native_executions == []


@pytest.mark.parametrize("resumed", [False, True])
def test_native_fallback_refuses_file_changes_during_wsl_preflight(worktrees, tool, monkeypatch, resumed):
    _, repo = worktrees
    run, executions = tool
    (repo / "app.py").write_text("checkpoint = True\n", encoding="utf-8")
    git(repo, "add", "--", "app.py")
    if resumed:
        git(repo, "commit", "-qm", "previous checkpoint")

    def changed_during_preflight(**_):
        (repo / "app.py").write_text("concurrent_edit = True\n", encoding="utf-8")
        if resumed:
            git(repo, "add", "--", "app.py")
        return "WSL unavailable"

    monkeypatch.setattr(sys.modules["f0_wsl"], "preflight", changed_during_preflight)
    assert run(repo, "--iterate-checkpoint") == 76
    assert git(repo, "show", "HEAD:app.py") == "checkpoint = True"
    assert (repo / "app.py").read_text(encoding="utf-8") == "concurrent_edit = True\n"
    assert executions == []


def test_retry_refuses_if_head_moves_after_checkpoint(worktrees, tool, monkeypatch):
    _, repo = worktrees
    run, executions = tool
    (repo / "app.py").write_text("checkpoint = True\n", encoding="utf-8")
    git(repo, "add", "--", "app.py")
    checkpoint = sys.modules["f0"].iterate_checkpoint

    def advance_head(repo, run_id):
        sha = checkpoint(repo, run_id)
        git(repo, "commit", "--allow-empty", "-qm", "another commit")
        return sha

    monkeypatch.setattr(sys.modules["f0"], "iterate_checkpoint", advance_head)
    assert run(repo, "--iterate-checkpoint") == 76
    assert git(repo, "log", "-1", "--format=%s") == "another commit"
    assert executions == []


@pytest.mark.parametrize("variable", ["GIT_INDEX_FILE", "GIT_CONFIG_COUNT"])
def test_checkpoint_refuses_inherited_git_overrides(worktrees, tool, monkeypatch, variable):
    _, repo = worktrees
    run, executions = tool
    head = git(repo, "rev-parse", "HEAD")
    monkeypatch.setenv(variable, "1")
    assert run(repo, "--iterate-checkpoint") == 77
    monkeypatch.delenv(variable)
    assert git(repo, "rev-parse", "HEAD") == head
    assert executions == []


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
def test_refusal_preserves_head_index_and_worktree(worktrees, tool, case, capsys):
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
    if case == "hook":
        assert "Git commit failed; inspect any changes left by hooks" in capsys.readouterr().err
