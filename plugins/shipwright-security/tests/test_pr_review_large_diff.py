"""Above 300 files GitHub serves no PR diff; the reviewer then computes it with git (release PRs)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "lib"))

import pr_review_gh  # noqa: E402

_REAL_RUN = subprocess.run


def _git(repo: Path, *args: str) -> str:
    cmd = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args]
    return _REAL_RUN(cmd, check=True, capture_output=True, text=True).stdout.strip()


def _commit(repo: Path, name: str) -> str:
    (repo / name).write_text(f"{name}\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


def _fake(monkeypatch: pytest.MonkeyPatch, error: str, merge_base: str, head: str, fetch_rc: int = 0) -> list[list[str]]:
    calls: list[list[str]] = []

    def run(args, **kwargs):
        calls.append(args)
        if args[:3] == ["gh", "pr", "diff"]:
            return subprocess.CompletedProcess(args, 1, b"", error.encode())
        if args[:2] == ["gh", "api"]:
            out = merge_base if "compare" in args[2] else json.dumps({"base": {"sha": merge_base}, "head": {"sha": head}})
            return subprocess.CompletedProcess(args, 0, out.encode(), b"")
        if "fetch" in args:
            return subprocess.CompletedProcess(args, fetch_rc, b"", b"boom")
        return _REAL_RUN(args, **kwargs)

    monkeypatch.setattr(pr_review_gh.subprocess, "run", run)
    return calls


@pytest.mark.covers("FR-01.17")
def test_a_diff_github_refuses_for_its_file_count_is_computed_with_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _git(tmp_path, "init", "-q")
    base = _commit(tmp_path, "one.txt")
    head = _commit(tmp_path, "two.txt")
    monkeypatch.chdir(tmp_path)
    calls = _fake(monkeypatch, "HTTP 406: Sorry, the diff exceeded the maximum number of files (300).", base, head)

    diff = pr_review_gh.fetch_pr_diff(7, "o/r")

    assert diff.startswith("diff --git a/two.txt b/two.txt") and "+two.txt" in diff and "one.txt" not in diff
    fetch = next(c for c in calls if "fetch" in c)
    assert fetch[1:3] == ["-c", "credential.helper=!gh auth git-credential"] and "--depth=1" in fetch
    assert fetch[-3:] == ["https://github.com/o/r.git", base, head]
    git_diff = next(c for c in calls if c[:2] == ["git", "diff"])
    assert "--no-ext-diff" in git_diff and "--no-textconv" in git_diff


@pytest.mark.covers("FR-01.17")
def test_any_other_diff_failure_still_stops_the_review(monkeypatch: pytest.MonkeyPatch):
    calls = _fake(monkeypatch, "HTTP 404: Not Found", "a" * 40, "b" * 40)

    with pytest.raises(RuntimeError, match="gh pr diff"):
        pr_review_gh.fetch_pr_diff(7, "o/r")

    assert len(calls) == 1


@pytest.mark.covers("FR-01.17")
@pytest.mark.parametrize(("merge_base", "fetch_rc", "match"), [("null", 0, "merge base"), ("a" * 40, 128, "failed")])
def test_a_fallback_that_cannot_get_the_commits_stops_the_review(monkeypatch, merge_base, fetch_rc, match):
    _fake(monkeypatch, "maximum number of files", merge_base, "b" * 40, fetch_rc)

    with pytest.raises(RuntimeError, match=match):
        pr_review_gh.fetch_pr_diff(7, "o/r")
