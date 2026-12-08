"""The same rule across history: renames, merges, parent baselines, ``--base``, the real hook."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from scripts.test_hygiene import is_ci
from shared.tests._anti_ratchet_repo import (
    BASELINE, REPO_ROOT, SCRIPT, baseline, check, commit, git, lines, make_repo, refused,
)

pytestmark = pytest.mark.covers("FR-01.17/AC10")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


def test_unlisted_debt_may_be_edited_and_renamed(repo):
    lines(repo, "debt.py", 340, "d")
    git(repo, "add", "debt.py")
    assert check(repo).returncode == 0
    git(repo, "mv", "debt.py", "moved.py")
    result = check(repo)
    assert result.returncode == 0, result.stderr


def test_a_listed_file_renamed_without_its_entry_is_refused(repo):
    git(repo, "mv", "listed.py", "renamed.py")
    result = check(repo)
    assert result.returncode == 1
    assert refused(result) == ["renamed.py"]


def test_a_listed_file_renamed_with_its_entry_passes(repo):
    git(repo, "mv", "listed.py", "renamed.py")
    baseline(repo, renamed=310)
    git(repo, "add", BASELINE)
    assert check(repo).returncode == 0


def _merge_main_into_branch(repo: Path, on_main) -> None:
    """Branch off, change main with ``on_main``, then leave the merge of main open."""
    git(repo, "checkout", "-q", "-b", "feature")
    lines(repo, "own.py", 5)
    commit(repo, "own")
    git(repo, "checkout", "-q", "main")
    on_main()
    commit(repo, "main moves")
    git(repo, "checkout", "-q", "feature")
    git(repo, "merge", "--no-commit", "--no-ff", "main")


def test_merging_main_does_not_refuse_debt_that_main_already_carries(repo):
    _merge_main_into_branch(repo, lambda: lines(repo, "from_main.py", 400))
    result = check(repo)
    assert result.returncode == 0, result.stderr


def test_a_file_the_merge_itself_pushes_over_is_refused(repo):
    _merge_main_into_branch(repo, lambda: lines(repo, "from_main.py", 5))
    lines(repo, "from_main.py", 301)
    git(repo, "add", "from_main.py")
    assert refused(check(repo)) == ["from_main.py"]


def test_worktree_with_base_refuses_a_committed_new_file(repo):
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    lines(repo, "fresh.py", 301)
    commit(repo)
    result = check(repo, "--worktree", "--base", base)
    assert result.returncode == 1, result.stderr
    assert refused(result) == ["fresh.py"]


def test_worktree_with_base_judges_only_this_branch_not_what_main_gained(repo):
    git(repo, "checkout", "-q", "-b", "feature")
    lines(repo, "twin.py", 301)
    commit(repo, "feature adds it")
    git(repo, "checkout", "-q", "main")
    lines(repo, "twin.py", 301)   # the supplied tip already has it; the merge-base does not
    lines(repo, "main_only.py", 400)
    tip = commit(repo, "main moves")
    git(repo, "checkout", "-q", "feature")
    assert refused(check(repo, "--worktree", "--base", tip)) == ["twin.py"]


def test_worktree_without_base_stays_advisory(repo):
    lines(repo, "fresh.py", 301)
    commit(repo)
    assert check(repo, "--worktree").returncode == 0


def test_an_unresolvable_base_fails_closed(repo):
    result = check(repo, "--worktree", "--base", "0" * 40)
    assert result.returncode == 1
    assert "base" in result.stderr


def test_base_is_refused_in_staged_mode(repo):
    assert check(repo, "--base", "HEAD").returncode == 2


def test_a_real_git_commit_is_refused_by_the_installed_hook(repo):
    if shutil.which("uv") is None:
        if is_ci():
            pytest.fail("uv is required: https://docs.astral.sh/uv/")
        pytest.skip("uv is not on PATH")
    for rel in ("scripts/hooks/pre-commit", "shared/scripts/hooks/anti_ratchet_check.py"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO_ROOT / "scripts" / "hooks" / "pre-commit", repo / "scripts" / "hooks" / "pre-commit")
    shutil.copytree(REPO_ROOT / "shared" / "scripts" / "lib", repo / "shared" / "scripts" / "lib",
                    ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SCRIPT, repo / "shared" / "scripts" / "hooks" / "anti_ratchet_check.py")
    (repo / "scripts" / "hooks" / "pre-commit").chmod(0o755)
    commit(repo, "install the gate")
    baseline(repo, listed=310)
    git(repo, "config", "core.hooksPath", "scripts/hooks")
    lines(repo, "fresh.py", 301)
    git(repo, "add", "fresh.py")
    result = git(repo, "commit", "-q", "-m", "too long", check=False)
    assert result.returncode != 0
    assert "fresh.py" in result.stderr


@pytest.mark.parametrize("old,new,count", [("notes.md", "notes.py", 301), ("pkg/SKILL.md", "pkg/skill.py", 350)])
def test_a_rename_into_a_stricter_limit_is_judged_by_the_old_path(repo, old, new, count):
    lines(repo, old, count)
    commit(repo, "allowed under the old name")
    git(repo, "mv", old, new)
    assert refused(check(repo)) == [new]


def test_dropping_an_entry_alone_is_refused_so_debt_cannot_be_laundered(repo):
    baseline(repo)
    git(repo, "add", BASELINE)
    assert refused(check(repo)) == ["listed.py"]
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    commit(repo, "drop the entry without the hook")
    lines(repo, "listed.py", 500, "l")
    commit(repo, "grow")
    assert refused(check(repo, "--worktree", "--base", base)) == ["listed.py"]


def test_the_commit_that_repairs_a_broken_baseline_is_not_blocked_by_it(repo):
    (repo / BASELINE).write_text("{ broken", encoding="utf-8")
    commit(repo, "broken")
    baseline(repo, listed=310)
    lines(repo, "debt.py", 321, "d")
    git(repo, "add", "-A")
    result = check(repo)
    assert result.returncode == 0, result.stderr


def test_a_parent_baseline_in_the_config_place_is_read(repo):
    git(repo, "rm", "-q", BASELINE)
    entries = {"version": 1, "entries": [{"path": "listed.py", "limit": 300, "current": 310}]}
    config = repo / ".shipwright" / "config"
    config.mkdir(parents=True)
    (config / BASELINE).write_text(json.dumps(entries), encoding="utf-8")
    commit(repo, "move the baseline")
    git(repo, "mv", "listed.py", "renamed.py")
    assert refused(check(repo)) == ["renamed.py"]


def test_every_parent_of_an_octopus_merge_counts(repo):
    for name in ("one", "two"):
        git(repo, "checkout", "-q", "-b", name, "main")
        lines(repo, f"from_{name}.py", 400, name)
        commit(repo, name)
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "--no-commit", "--no-ff", "one", "two")
    result = check(repo)
    assert result.returncode == 0, result.stderr


def test_the_pr_comment_names_a_refused_file_and_is_not_green(repo, tmp_path):
    lines(repo, "fresh.py", 301)
    git(repo, "add", "fresh.py")
    ratchet = tmp_path / "ratchet.json"
    ratchet.write_text(check(repo).stdout, encoding="utf-8")
    builder = SCRIPT.parent / "build_bloat_diff.py"
    body = subprocess.run(
        [sys.executable, str(builder), "--base", str(repo / BASELINE), "--head", str(repo / BASELINE),
         "--ratchet", str(ratchet)],
        capture_output=True, text=True, encoding="utf-8", check=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    ).stdout
    assert "ANTI-RATCHET BLOCK" in body
    assert "| `fresh.py` | 300 | 301 |" in body
    assert "white_check_mark" not in body


@pytest.mark.parametrize("flags,code", [(("--require-baseline",), 1), ((), 0)])
def test_git_failing_blocks_only_where_the_baseline_is_required(tmp_path, flags, code):
    plain = tmp_path / "no-git"
    plain.mkdir()
    baseline(plain)
    result = check(plain, *flags)
    if not flags:
        assert "NOT checked" in result.stderr
    assert result.returncode == code, result.stderr


def test_a_file_name_with_a_line_feed_cannot_slip_through(repo):
    lines(repo, "blob.txt", 301)
    sha = git(repo, "hash-object", "-w", "blob.txt").stdout.strip()
    git(repo, "-c", "core.protectNTFS=false", "update-index", "--add", "--cacheinfo", f"100644,{sha},new\nfile.py")
    assert refused(check(repo)) == ["new\nfile.py"]
