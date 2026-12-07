"""The run-id cross-check reads a ``Run-ID`` line wherever it stands in a commit message.

The F6 footer is followed by a blank line and ``Co-Authored-By`` in real commits, which git's own
trailer parser does not read, so the check compared nothing.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
for _p in (str(_SCRIPTS), str(_SCRIPTS / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from conversion_report import Unusable  # noqa: E402
from conversion_wave_merge_tree import cross_check_run_id  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC121")

_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.test", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
_FOOTER = "feat: x\n\nRun-ID: iterate-2026-01-01-mine\n\nCo-Authored-By: x <x@example.test>"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, env={**os.environ, **_ENV})


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "base")
    _git(tmp_path, "branch", "base")
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", _FOOTER)
    return tmp_path


def test_another_run_id_is_refused_when_a_blank_line_follows_it(repo: Path) -> None:
    with pytest.raises(Unusable, match="iterate-2026-01-01-mine"):
        cross_check_run_id(repo, "base", "HEAD", "iterate-2026-01-01-other")


def test_the_units_own_run_id_passes(repo: Path) -> None:
    cross_check_run_id(repo, "base", "HEAD", "iterate-2026-01-01-mine")
