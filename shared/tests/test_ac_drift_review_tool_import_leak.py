"""Regression: running the drift reviewer's main() in process must not leave the compliance plugin's ``scripts`` package behind.

The tool puts the compliance plugin first on ``sys.path`` and imports its ``lib`` modules; when main() ran in a pytest process, a later
test file's ``from scripts.lib import ...`` then resolved to the plugin's ``scripts`` instead of ``shared/scripts``. One pytest root, one process.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.10")  # advisory drift information; no AC is claimed

_TESTS = Path(__file__).resolve().parent


def test_the_tool_main_leaves_sys_path_and_scripts_modules_as_it_found_them():
    """Two files in the order that used to fail run green in one process."""
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "test_ac_drift_review_tool.py", "test_ci_yml_keystone_step_shape.py", "-q", "-p", "no:randomly", "-p", "no:cacheprovider"],
        cwd=_TESTS, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    assert done.returncode == 0, (done.stdout + done.stderr)[-800:]
