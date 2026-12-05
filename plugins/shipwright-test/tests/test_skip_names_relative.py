"""ui_consistency_check and screenshot_check skip vendor folders BELOW the project only."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "lib"))

import screenshot_check as sc  # noqa: E402
from lib.ui_consistency_check import _discover_page_files  # noqa: E402


@pytest.mark.covers("FR-01.06")
@pytest.mark.parametrize("above", ["node_modules", ".next"])
def test_pages_of_a_project_under_a_skip_named_folder_are_still_discovered(tmp_path, above):
    root = tmp_path / above / "proj"
    (root / "src" / "app" / "home").mkdir(parents=True)
    (root / "src" / "app" / "home" / "page.tsx").write_text("export default 1", encoding="utf-8")
    (root / "src" / "components" / above).mkdir(parents=True)  # nested: still left out
    (root / "src" / "components" / above / "x.tsx").write_text("export default 2", encoding="utf-8")

    assert [f.name for f in _discover_page_files(root)] == ["page.tsx"]  # the nested node_modules/ is left out


@pytest.mark.covers("FR-01.06")
def test_playwright_dirs_of_a_project_under_node_modules_are_still_found(tmp_path):
    root = tmp_path / "node_modules" / "proj"
    (root / "web").mkdir(parents=True)
    (root / "web" / "playwright.config.ts").write_text("export default {}", encoding="utf-8")
    (root / "vendor" / "node_modules").mkdir(parents=True)
    (root / "vendor" / "node_modules" / "playwright.config.ts").write_text("export default {}", encoding="utf-8")

    assert sc._playwright_dirs(root) == [root / "web"]
