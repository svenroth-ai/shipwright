"""``anti_ratchet_check.py`` refuses a file a change newly pushes over its limit (staged rule).

Only files in the change are judged, so unlisted debt that was there before is
never held against a later change. Real git repositories.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from shared.tests._anti_ratchet_repo import (
    BASELINE, SCRIPT, baseline, check, git, lines, make_repo, refused,
)

pytestmark = pytest.mark.covers("FR-01.17/AC10")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


@pytest.mark.parametrize("rel,count", [("fresh.py", 301), ("small.py", 301), ("pkg/SKILL.md", 401),
                                       ("plugins/shipwright-build/x.py", 301)])
def test_staged_refuses_a_file_newly_over_its_limit(repo, rel, count):
    lines(repo, rel, count)
    git(repo, "add", rel)
    result = check(repo)
    assert result.returncode == 1, result.stderr
    assert refused(result) == [rel]
    assert rel in result.stderr


@pytest.mark.parametrize("rel,count", [("fresh.py", 300), ("notes.md", 900), ("data.json", 900),
                                       ("pkg/SKILL.md", 400), ("tests/fixtures/big.py", 900),
                                       ("pkg/build/out.py", 900), ("node_modules/a.js", 900)])
def test_staged_allows_what_no_limit_forbids(repo, rel, count):
    lines(repo, rel, count)
    git(repo, "add", rel)
    assert check(repo).returncode == 0


def test_dropping_the_entry_of_an_edited_oversize_file_is_refused(repo):
    lines(repo, "listed.py", 309, "l")
    baseline(repo)
    git(repo, "add", "-A")
    assert refused(check(repo)) == ["listed.py"]


def test_the_staged_entry_accepts_the_file_and_an_unstaged_one_does_not(repo):
    lines(repo, "fresh.py", 350)
    git(repo, "add", "fresh.py")
    baseline(repo, listed=310, fresh=350)
    assert check(repo).returncode == 1
    git(repo, "add", BASELINE)
    assert check(repo).returncode == 0


def test_staged_measures_the_index_not_the_working_tree(repo):
    lines(repo, "fresh.py", 10)
    git(repo, "add", "fresh.py")
    lines(repo, "fresh.py", 500)
    assert check(repo).returncode == 0


def test_a_non_ascii_path_is_judged(repo):
    lines(repo, "grün.py", 301)
    git(repo, "add", "-A")
    assert refused(check(repo)) == ["grün.py"]


def test_a_project_root_below_the_git_root_is_judged_by_its_own_paths(repo):
    sub = repo / "sub"
    lines(sub, "fresh.py", 301)
    baseline(sub)
    git(repo, "add", "sub")
    assert refused(check(sub)) == ["fresh.py"]


def test_the_first_commit_of_a_repository_is_judged(tmp_path):
    root = tmp_path / "new"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    lines(root, "fresh.py", 301)
    baseline(root)
    git(root, "add", "-A")
    assert refused(check(root)) == ["fresh.py"]


def test_no_baseline_still_skips(repo):
    git(repo, "rm", "-q", BASELINE)
    lines(repo, "fresh.py", 301)
    git(repo, "add", "fresh.py")
    assert check(repo).returncode == 0


def test_the_script_itself_refuses_as_the_hook_calls_it(repo):
    lines(repo, "fresh.py", 301)
    git(repo, "add", "fresh.py")
    result = subprocess.run([sys.executable, str(SCRIPT), "--project-root", str(repo), "--require-baseline"],
                            capture_output=True)
    assert result.returncode == 1
    assert b"fresh.py: 301 lines (limit 300)" in result.stderr

