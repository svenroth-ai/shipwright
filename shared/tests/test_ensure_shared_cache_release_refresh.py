"""The session-start repair brings ``plugins/`` and ``shared/`` to the installed release (issue #1364)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ensure_shared_cache_fixtures import (  # noqa: E402
    cache_and_marketplace,
    hook_module,
    install,
    make_shared,
    place_hook,
    run,
)

NAME = "shipwright-x"
MANIFEST = ".claude-plugin/plugin.json"
posix_links = pytest.mark.skipif(os.name == "nt", reason="symlinked mirrors are a POSIX layout; CI is Linux")


def files(release: str, **extra: str) -> dict[str, str]:
    return {MANIFEST: json.dumps({"version": release}), "scripts/a.py": f"V = '{release}'\n", **extra}


def read(tree: Path) -> str:
    return (tree / "scripts" / "a.py").read_text(encoding="utf-8")


def heal(cache: Path) -> tuple[bool, bool]:
    ready: list[bool] = []
    changed = hook_module()._heal_plugins(cache, cache / "plugins", ready)
    return changed, ready == [True]


@pytest.fixture
def cache(tmp_path: Path) -> Path:
    root, _ = cache_and_marketplace(tmp_path)
    install(root, NAME, "0.9.0", files("0.9.0"))
    install(root, NAME, "0.10.0", files("0.10.0"))
    return root


def mirror_of(cache: Path, version: str) -> Path:
    mirror = cache / "plugins" / NAME
    shutil.copytree(cache / NAME / version, mirror)
    return mirror


@pytest.mark.covers("FR-01.24/AC171")
def test_a_complete_copied_mirror_of_an_older_release_is_overlaid_once(cache: Path) -> None:
    mirror = mirror_of(cache, "0.9.0")
    assert heal(cache) == (True, True)
    assert read(mirror) == "V = '0.10.0'\n"
    assert heal(cache) == (False, True)


@pytest.mark.covers("FR-01.24/AC171")
def test_an_interrupted_overlay_is_retried(cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mirror = mirror_of(cache, "0.9.0")
    install(cache, NAME, "0.10.0", {"scripts/new.py": "N = 1\n"})
    hook = hook_module()

    def half(source, target, **_kw):
        (Path(target) / "scripts" / "new.py").write_text("N = 1\n", encoding="utf-8")
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(hook.refresh.shutil, "copytree", half)
        assert heal(cache) == (False, False)
    assert not (mirror / MANIFEST).exists(), "the manifest must be written last"
    assert read(mirror) == "V = '0.9.0'\n"
    assert heal(cache) == (True, True) and read(mirror) == "V = '0.10.0'\n"


@pytest.mark.covers("FR-01.24/AC171")
@posix_links
@pytest.mark.parametrize("old", ["0.9.0", "0.1.0"])  # still installed, and already removed
def test_a_link_into_an_older_version_is_repointed(cache: Path, old: str) -> None:
    link = cache / "plugins" / NAME
    link.parent.mkdir()
    link.symlink_to(cache / NAME / old, target_is_directory=True)
    assert heal(cache) == (True, True)
    assert link.is_symlink() and read(link) == "V = '0.10.0'\n"
    if old == "0.9.0":
        assert read(cache / NAME / old) == "V = '0.9.0'\n", "written through the link"


@pytest.mark.covers("FR-01.24/AC171")
@posix_links
def test_a_link_leading_elsewhere_is_left_alone(cache: Path, tmp_path: Path) -> None:
    elsewhere = tmp_path / "checkout"
    elsewhere.mkdir()
    link = cache / "plugins" / NAME
    link.parent.mkdir()
    link.symlink_to(elsewhere, target_is_directory=True)
    assert heal(cache) == (False, False)
    assert link.resolve() == elsewhere.resolve() and not list(elsewhere.iterdir())


@pytest.mark.covers("FR-01.24")  # Windows only: skipped in the Linux gate, so it proves no AC
@pytest.mark.skipif(os.name != "nt", reason="directory junctions exist on Windows only")
def test_a_junction_is_never_written_through_and_does_not_switch_hooks_off(cache: Path) -> None:
    link = cache / "plugins" / NAME
    link.parent.mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(cache / NAME / "0.9.0")],
                   check=True, capture_output=True)
    assert heal(cache) == (False, True)
    assert read(cache / NAME / "0.9.0") == "V = '0.9.0'\n"


@pytest.mark.covers("FR-01.24/AC171")
def test_a_mirror_without_a_manifest_is_stale(cache: Path) -> None:
    mirror = mirror_of(cache, "0.10.0")
    (mirror / MANIFEST).unlink()
    (mirror / "scripts" / "a.py").write_text("half", encoding="utf-8")
    assert heal(cache) == (True, True) and read(mirror) == "V = '0.10.0'\n"


@pytest.mark.covers("FR-01.24/AC171")
@posix_links
def test_a_mirror_containing_a_link_is_not_written(cache: Path, tmp_path: Path) -> None:
    mirror = mirror_of(cache, "0.9.0")
    outside = tmp_path / "outside"
    shutil.move(str(mirror / "scripts"), outside)
    (mirror / "scripts").symlink_to(outside, target_is_directory=True)
    assert heal(cache) == (False, True)
    assert hook_module().refresh.mirror_current(cache / NAME / "0.10.0", mirror, hook_module()._IGNORE,
                                                hook_module()._incomplete), "check and repair must agree"
    assert (outside / "a.py").read_text(encoding="utf-8") == "V = '0.9.0'\n"


@pytest.fixture
def released(tmp_path: Path):
    """Installed release 2.0.0 with a complete ``shared/`` still holding release 1.0.0."""
    cache, clone_shared = cache_and_marketplace(tmp_path)
    make_shared(clone_shared)
    make_shared(cache / "shared")
    install(cache, NAME, "2.0.0", files("2.0.0"))
    code = Path("scripts") / "lib" / "project_root.py"

    def clone_is(release: str) -> None:
        manifest = clone_shared.parent / "plugins" / NAME / MANIFEST
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"version": release}), encoding="utf-8")
        (clone_shared / code).write_text(f"# {release}\n", encoding="utf-8")

    (cache / "shared" / code).write_text("# 1.0.0\n", encoding="utf-8")
    script = place_hook(cache)
    return cache, clone_is, script, lambda: (cache / "shared" / code).read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.24/AC171")
def test_shared_follows_the_installed_release_although_no_file_is_missing(released) -> None:
    cache, clone_is, script, shared_code = released
    clone_is("2.0.0")
    result = run(script)
    assert shared_code() == "# 2.0.0\n" and "self-healed" in result.stderr, result.stderr
    assert (cache / ".shared-release").read_text(encoding="utf-8") == "2.0.0"
    assert "self-healed" not in run(script).stderr


@pytest.mark.covers("FR-01.24/AC171")
@pytest.mark.parametrize("clone", ["1.0.0", "3.0.0"])
def test_a_clone_of_another_release_only_adds_missing_files(released, clone: str) -> None:
    cache, clone_is, script, shared_code = released
    clone_is(clone)
    (cache.parent.parent / "marketplaces" / "shipwright" / "shared" / "added.py").write_text("", encoding="utf-8")
    result = run(script)
    assert shared_code() == "# 1.0.0\n" and (cache / "shared" / "added.py").exists()
    assert not (cache / ".shared-release").exists()
    assert f"clone is release {clone}" in result.stderr
    assert hook_module()._cache_current(cache), "a mismatched clone must not switch the session hooks off"


@pytest.mark.covers("FR-01.24/AC171")
def test_added_files_are_replaced_once_the_releases_match_again(released) -> None:
    cache, clone_is, script, _shared_code = released
    source = cache.parent.parent / "marketplaces" / "shipwright" / "shared" / "added.py"
    clone_is("2.0.0")
    source.write_text("2", encoding="utf-8")
    run(script)
    (cache / "shared" / "added.py").unlink()
    clone_is("3.0.0")
    source.write_text("3", encoding="utf-8")
    run(script)
    clone_is("2.0.0")
    source.write_text("2", encoding="utf-8")
    run(script)
    assert (cache / "shared" / "added.py").read_text(encoding="utf-8") == "2"
    assert "self-healed" not in run(script).stderr


def refresh_once(cache: Path, fallback: Path | None = None) -> tuple[bool, bool]:
    hook = hook_module()
    return hook.refresh.refresh_shared(cache, cache / "shared", hook._same_name_shared(cache), fallback,
                                       hook._installed(cache), hook._version_key, hook._IGNORE, hook._incomplete)


@pytest.mark.covers("FR-01.24/AC171")
@pytest.mark.parametrize("clone_afterwards", ["2.0.0", "3.0.0"])
def test_an_unfinished_shared_copy_is_never_current_and_is_completed(
        released, monkeypatch: pytest.MonkeyPatch, clone_afterwards: str) -> None:
    cache, clone_is, _script, shared_code = released
    clone_is("2.0.0")
    assert not hook_module()._cache_current(cache), "a stale shared/ must not count as current"

    def fail(*_a, **_kw):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(hook_module().refresh.shutil, "copytree", fail)
        assert refresh_once(cache) == (False, False)
    clone_is(clone_afterwards)
    assert not hook_module()._cache_current(cache)
    assert refresh_once(cache) == (True, True)
    assert shared_code() == f"# {clone_afterwards}\n"
    assert (cache / ".shared-release").read_text(encoding="utf-8") == clone_afterwards


@pytest.mark.covers("FR-01.24/AC171")
def test_a_shared_tree_that_lost_its_sentinel_is_restored(released) -> None:
    cache, clone_is, script, shared_code = released
    clone_is("3.0.0")
    (cache / "shared" / "scripts" / "lib" / "project_root.py").unlink()
    run(script)
    assert shared_code() == "# 3.0.0\n"


@pytest.mark.covers("FR-01.24/AC171")
def test_an_unreadable_release_falls_back_to_the_file_set(released) -> None:
    cache, _clone_is, script, shared_code = released
    result = run(script)
    assert shared_code() == "# 1.0.0\n" and "(shared" not in result.stderr, result.stderr


@pytest.mark.covers("FR-01.24/AC171")
@posix_links
def test_a_shared_tree_containing_a_link_is_current_for_check_and_repair(released, tmp_path: Path) -> None:
    cache, clone_is, _script, shared_code = released
    clone_is("2.0.0")
    outside = tmp_path / "outside"
    outside.mkdir()
    (cache / "shared" / "linked").symlink_to(outside, target_is_directory=True)
    assert refresh_once(cache) == (False, True)
    assert hook_module()._cache_current(cache) is False  # the plugin mirror is still absent here
    heal(cache)
    assert hook_module()._cache_current(cache) and shared_code() == "# 1.0.0\n"


@pytest.mark.covers("FR-01.24/AC171")
def test_an_unfinished_copy_is_completed_when_no_release_can_be_read(released) -> None:
    cache, _clone_is, _script, _shared_code = released
    (cache / ".shared-release").write_text("copying", encoding="utf-8")
    assert not hook_module()._cache_current(cache)
    assert refresh_once(cache) == (True, True)
    assert not (cache / ".shared-release").exists()
