"""The prompt-injection scan skips folder names below the scan root only (a project under ``build/`` was skipped whole)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "scripts" / "tools"))

import prompt_injection_scan as scanner  # noqa: E402


@pytest.mark.covers("FR-01.07")
@pytest.mark.parametrize("above", ["build", "dist", "fixtures", "node_modules"])
def test_a_project_that_sits_under_a_skip_dir_is_still_scanned(tmp_path, above):
    """The skip names count below the scan root only (a root under ``build/`` was skipped whole: a clean report of nothing)."""
    root = tmp_path / above / "proj"
    (root / "src").mkdir(parents=True)
    (root / "src" / "a.md").write_text("# A", encoding="utf-8")
    (root / "dist").mkdir()
    (root / "dist" / "b.md").write_text("# B", encoding="utf-8")

    names = {f.name for f in scanner.iter_scannable_files(root)}
    assert names == {"a.md"}  # the nested dist/ is still skipped
    assert scanner._is_excluded(root / "dist" / "b.md", root)
    assert not scanner._is_excluded(root / "src" / "a.md", root)
