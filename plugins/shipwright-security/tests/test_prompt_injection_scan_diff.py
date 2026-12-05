"""Regression for PR #125: the ``--diff`` scan path must apply the same
``SKIP_DIRS`` / ``SELF_REFERENCE_PATHS`` exclusion as the full-tree walk.

Since ``scan_python`` became string-literal aware (it blanks STRING / COMMENT
token spans before matching), the scanner's own source/tests — which carry
dynamic-execution pattern literals by design — no longer self-flag on a raw
scan. The ``SELF_REFERENCE_PATHS`` exclusion is retained as belt-and-suspenders
for the ``--diff`` path. Kept in its own file so the heavily-baselined
``test_prompt_injection_scan.py`` is not grown.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "scripts" / "tools"))

import prompt_injection_scan as scanner  # noqa: E402

REPO_ROOT = PLUGIN_ROOT.parents[1]


class TestDiffModeExclusion:
    def test_self_reference_files_are_excluded(self):
        for rel in scanner.SELF_REFERENCE_PATHS:
            assert scanner._is_excluded(REPO_ROOT / rel, REPO_ROOT), rel

    def test_skip_dir_file_excluded(self):
        p = REPO_ROOT / "plugins/shipwright-security/tests/fixtures/x.py"
        assert scanner._is_excluded(p, REPO_ROOT)

    def test_ordinary_file_not_excluded(self):
        p = REPO_ROOT / "plugins/shipwright-security/scripts/tools/scan.py"
        assert not scanner._is_excluded(p, REPO_ROOT)

    def test_self_reference_files_no_longer_self_flag_but_stay_excluded(self):
        # The literal-aware scan_python means the scanner's own source/tests —
        # whose dynamic-exec patterns are all STRING LITERALS — no longer
        # self-flag on a raw scan (a revert of that fix would re-break this).
        # The SELF_REFERENCE exclusion is kept as belt-and-suspenders anyway.
        for rel in scanner.SELF_REFERENCE_PATHS:
            target = REPO_ROOT / rel
            assert scanner.scan_file(target, REPO_ROOT) == [], f"{rel} should not self-flag"
            assert scanner._is_excluded(target, REPO_ROOT), rel


class TestGetChangedFilesSubfolder:
    """--path may be a subfolder of the repo; git prints top-level paths
    unless told otherwise, and quotes non-ASCII names by default."""

    def _git(self, cwd, *args):
        import subprocess

        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=cwd, check=True, capture_output=True,
        )

    @pytest.mark.covers("FR-01.07")
    def test_subfolder_root_and_non_ascii_names(self, tmp_path):
        repo = tmp_path / "repo"
        sub = repo / "pkg"
        sub.mkdir(parents=True)
        (repo / "base.txt").write_text("x", encoding="utf-8")
        self._git(repo, "init", "-q", "-b", "main")
        self._git(repo, "add", "-A")
        self._git(repo, "commit", "-q", "-m", "base")
        self._git(repo, "checkout", "-q", "-b", "feat")
        (sub / "a.py").write_text("x = 1\n", encoding="utf-8")
        (sub / "grüsse.py").write_text("y = 2\n", encoding="utf-8")
        (repo / "outside.py").write_text("z = 3\n", encoding="utf-8")
        self._git(repo, "add", "-A")
        self._git(repo, "commit", "-q", "-m", "change")

        found = scanner.get_changed_files("main", sub)

        assert sorted(p.name for p in found) == ["a.py", "grüsse.py"]
        assert all(p.is_file() and sub in p.parents for p in found)
