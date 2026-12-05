"""route_crawler skips vendor and build folders BELOW the project only (a project under build/ or out/ lost every route)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from route_crawler import extract_static_routes  # noqa: E402


@pytest.mark.covers("FR-01.06")
@pytest.mark.parametrize("above", ["build", "out", "dist", "node_modules", ".next"])
def test_a_project_under_a_skip_named_folder_still_yields_its_routes(tmp_path, above):
    root = tmp_path / above / "proj"
    (root / "src").mkdir(parents=True)
    (root / "src" / "router.tsx").write_text("const r = [{ path: '/home' }];", encoding="utf-8")
    (root / "dist").mkdir()
    (root / "dist" / "router.tsx").write_text("const r = [{ path: '/bundled' }];", encoding="utf-8")

    assert extract_static_routes(root) == ["/home"]  # the nested dist/ is still left out
