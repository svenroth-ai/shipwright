"""G2 never judges the release commit itself (agent-docs A1b): the audit before the commit and the one after it must agree."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit import group_g  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.10")
OWN_LIST = {"g2_stoplist": ["docs", "ci"]}   # a project's own list replaces the default one, and has no "release" in it


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_the_release_commit_is_no_g2_finding_with_a_project_stoplist_without_release(tmp_path):
    for cmd in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        _git(tmp_path, *cmd)
    (tmp_path / "a.txt").write_text("a\n", encoding="utf-8")
    _git(tmp_path, "add", "a.txt")
    _git(tmp_path, "commit", "-q", "-m", "docs: first")
    _git(tmp_path, "tag", "v1.0.0")
    (tmp_path / "a.txt").write_text("b\n", encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "fix(ci): change")
    before = group_g._check_g2(tmp_path, OWN_LIST)   # the candidate audit: the release commit does not exist yet
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "chore(release): v1.1.0")
    after = group_g._check_g2(tmp_path, OWN_LIST)   # the post-commit audit: it is the newest commit since the last tag
    assert before[0] == "pass" and after[0] == "pass", (before, after)
    assert after[2] == before[2] == []   # the same open ids
