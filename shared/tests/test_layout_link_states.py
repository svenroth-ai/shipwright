"""Root-files follow-up: a migrated project whose new folder or file is a link, or a checkout that cannot make links.

``.shipwright/config`` may be a directory link (a Windows junction, a POSIX symlink), and a checkout with
``core.symlinks=false`` turns a committed link into a small text file holding the target path. In none of these
states may the resolver send a reader back to the root (where only the pointer stub sits) or report the file as absent:
the new place is fixed by the registry and a link there is a copy, never "absent".
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "shared" / "scripts"))

from lib import shipwright_paths as sp  # noqa: E402
from lib import shipwright_pointer  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


@pytest.fixture(autouse=True)
def _flipped(monkeypatch):
    monkeypatch.setenv(sp.TEST_FLIPPED_ENV, "1")


def _stub_at_root(root: Path) -> None:
    (root / "shipwright_run_config.json").write_bytes(shipwright_pointer.render("0.38.0"))


def _link_dir(link: Path, target: Path) -> bool:
    """A directory link at *link*: a junction on Windows (no privilege needed), a symlink elsewhere."""
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        done = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, check=False)
        return done.returncode == 0
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        return False
    return True


def _expected(root: Path) -> Path:
    return root / ".shipwright" / "config" / "shipwright_run_config.json"


def test_a_linked_config_folder_resolves_to_the_new_place(tmp_path: Path):
    real = tmp_path / "elsewhere"
    real.mkdir()
    (real / "shipwright_run_config.json").write_text("{}", encoding="utf-8")
    root = tmp_path / "proj"
    root.mkdir()
    if not _link_dir(root / ".shipwright" / "config", real):
        pytest.skip("this host cannot create a directory link")
    _stub_at_root(root)
    assert sp.path("run_config", root) == _expected(root)
    assert _expected(root).is_file()


def test_a_file_link_that_arrived_as_text_resolves_to_the_new_place(tmp_path: Path):
    """core.symlinks=false, a committed link to the FILE: it arrives as a plain text file holding the target. The resolver
    still names the new place (the caller's own read then reports the unreadable content); it never falls back to the stub."""
    root = tmp_path / "proj"
    config = root / ".shipwright" / "config"
    config.mkdir(parents=True)
    (config / "shipwright_run_config.json").write_text("../../elsewhere/shipwright_run_config.json", encoding="utf-8")
    _stub_at_root(root)
    assert sp.path("run_config", root) == _expected(root)


def test_a_dangling_link_at_the_new_place_is_a_copy_not_absent(tmp_path: Path):
    root = tmp_path / "proj"
    config = root / ".shipwright" / "config"
    config.mkdir(parents=True)
    link = config / "shipwright_run_config.json"
    try:
        os.symlink(tmp_path / "gone.json", link)
    except OSError:
        pytest.skip("this host cannot create symlinks")
    _stub_at_root(root)
    assert sp.path("run_config", root) == _expected(root)


def test_a_folder_link_that_arrived_as_text_is_a_loud_incomplete_migration(tmp_path: Path):
    """core.symlinks=false, a committed link to the FOLDER: ``.shipwright/config`` arrives as a text file, so the new copy
    cannot exist. With the stub at the root that is an incomplete migration: a loud error naming the fix, never a silent
    fall back to the stub or to defaults."""
    root = tmp_path / "proj"
    (root / ".shipwright").mkdir(parents=True)
    (root / ".shipwright" / "config").write_text("../elsewhere", encoding="utf-8")
    _stub_at_root(root)
    with pytest.raises(sp.LayoutError) as caught:
        sp.path("run_config", root)
    assert caught.value.code == "incomplete_migration"


def test_without_a_root_file_a_dangling_link_still_resolves_to_the_new_place(tmp_path: Path):
    """The flip decides this state: no stub and no root file, only a dangling link at the new place. It is a copy (never
    "absent"), so the answer is the new place and not a path a writer would create through."""
    root = tmp_path / "proj"
    config = root / ".shipwright" / "config"
    config.mkdir(parents=True)
    try:
        os.symlink(tmp_path / "gone.json", config / "shipwright_run_config.json")
    except OSError:
        pytest.skip("this host cannot create symlinks")
    assert sp.path("run_config", root) == _expected(root)
