"""The release's own lock sidecars do not count as unrelated work (#1351), and nothing else is let through."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from lib import candidate_scope, release_locks  # noqa: E402
from lib.file_lock import file_lock  # noqa: E402
from lib.shipwright_paths import lock_beside  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.09/AC18")


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def _project(tmp_path: Path, folder: str = "") -> Path:
    """A repository whose project root is ``folder`` (``""``: the top), with the locks made by the real lock helper."""
    repo = tmp_path / "repo"
    root = repo / folder
    root.mkdir(parents=True)
    _git(repo, "init", "-q")
    (root / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
    (root / "shipwright_events.jsonl").write_text("", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "init")
    for data in ("CHANGELOG.md", "shipwright_events.jsonl"):
        with file_lock(lock_beside(root / data)):
            pass
    return root


@pytest.mark.parametrize("folder", ["", "my app"])
def test_the_locks_the_lock_helper_leaves_do_not_refuse_the_candidate_audit(tmp_path, folder):
    root = _project(tmp_path, folder)
    assert all((root / name).is_file() for name in release_locks.NAMES)
    assert candidate_scope.refusal(root, ["CHANGELOG.md"]) is None


@pytest.mark.parametrize("spoil", ["content", "other_name", "other_folder", "tracked"])
def test_anything_else_still_refuses(tmp_path, spoil):
    root = _project(tmp_path)
    if spoil == "content":
        (root / "CHANGELOG.md.lock").write_text("x", encoding="utf-8")
        expected = "CHANGELOG.md.lock"
    elif spoil == "other_name":
        (root / "other.lock").write_text("", encoding="utf-8")
        expected = "other.lock"
    elif spoil == "other_folder":
        (root / "sub").mkdir()
        (root / "sub" / "CHANGELOG.md.lock").write_text("", encoding="utf-8")
        expected = "sub/CHANGELOG.md.lock"
    else:
        _git(root, "add", "-f", "CHANGELOG.md.lock")
        expected = "CHANGELOG.md.lock"
    assert expected in candidate_scope.refusal(root, ["CHANGELOG.md"])


def test_the_second_name_of_a_rename_is_never_read_as_a_lock_record(tmp_path):
    root = _project(tmp_path)
    porcelain = "R  new\0?? CHANGELOG.md.lock\0?? CHANGELOG.md.lock\0"
    assert release_locks.strip(porcelain, root) == "R  new\0?? CHANGELOG.md.lock\0"


@pytest.mark.parametrize("folder", ["", "my app", "z\u00fcrich"])
def test_the_line_form_drops_the_locks_however_git_spells_the_folder(tmp_path, folder):
    root = _project(tmp_path, folder)
    (root / "stray.txt").write_text("x", encoding="utf-8")
    left = release_locks.strip(_git(root, "status", "--porcelain"), root, sep="\n")
    assert "stray.txt" in left and ".lock" not in left


def test_a_user_who_hides_untracked_files_is_still_not_blocked_by_the_locks(tmp_path):
    root = _project(tmp_path)
    _git(root, "config", "status.showUntrackedFiles", "no")
    porcelain = _git(root, "status", "--porcelain", "-uall", "-z")
    assert "CHANGELOG.md.lock" in porcelain
    assert release_locks.strip(porcelain, root) == ""

