"""A package name from ``package.json`` is a path component: it must not leave ``node_modules``.

U6d review finding: ``detect_npm_version`` and ``detect_npm_license`` joined the name into
``node_modules/<name>/package.json`` without a check, so a name such as ``../../x`` read a
``package.json`` outside ``node_modules``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lib.collectors import NOT_INSTALLED
from scripts.lib.collectors._npm_license import detect_npm_license, detect_npm_version

pytestmark = pytest.mark.covers("FR-01.10/AC23")

_PLANTED = {"name": "planted", "version": "6.6.6", "license": "PLANTED-LICENSE"}


def _package_json(directory: Path, data: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "package.json").write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """A manifest dir with an installed package and a foreign package.json next to ``node_modules``."""
    manifest = tmp_path / "proj"
    _package_json(manifest / "node_modules" / "left-pad", {"version": "1.3.0", "license": "MIT"})
    _package_json(manifest / "node_modules" / "@scope" / "tool", {"version": "2.0.0", "license": "ISC"})
    _package_json(tmp_path / "outside", _PLANTED)
    _package_json(manifest / "sibling", _PLANTED)
    return manifest


@pytest.mark.parametrize("name", [
    "../../outside",
    "../sibling",
    "..",
    ".",
    "left-pad/../../../outside",
    "a/b",
    "@scope/tool/extra",
    "@scope/..",
    "@../..",
    "..\\..\\outside",
    "C:evil",
    "bad\0name",
    "",
])
def test_a_name_that_could_leave_node_modules_reads_nothing(project: Path, name: str) -> None:
    assert detect_npm_version(project, name) is None
    assert detect_npm_license(project, name) == NOT_INSTALLED


def test_plain_and_scoped_names_still_resolve(project: Path) -> None:
    assert detect_npm_version(project, "left-pad") == "1.3.0"
    assert detect_npm_license(project, "left-pad") == "MIT"
    assert detect_npm_version(project, "@scope/tool") == "2.0.0"
    assert detect_npm_license(project, "@scope/tool") == "ISC"


def test_an_absolute_name_reads_nothing(project: Path, tmp_path: Path) -> None:
    absolute = str(tmp_path / "outside")
    assert detect_npm_version(project, absolute) is None
    assert detect_npm_license(project, absolute) == NOT_INSTALLED
