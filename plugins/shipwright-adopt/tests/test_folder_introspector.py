"""Unit tests for folder_introspector.introspect_folders."""

from pathlib import Path

import pytest

from lib.folder_introspector import introspect_folders


def test_nextjs_layers(nextjs_repo: Path) -> None:
    result = introspect_folders(nextjs_repo)
    layer_names = {layer["name"] for layer in result["layers"]}
    assert "presentation" in layer_names
    # Check some paths under presentation
    presentation = next(l for l in result["layers"] if l["name"] == "presentation")
    assert any("app" in p for p in presentation["paths"])


def test_python_cli_layers(python_cli: Path) -> None:
    result = introspect_folders(python_cli)
    # No strongly-layered structure in the minimal fixture; may be empty.
    # Just assert the shape is correct.
    assert "layers" in result
    assert "loc_by_layer" in result


def test_empty_project(tmp_path: Path) -> None:
    result = introspect_folders(tmp_path)
    assert result["layers"] == []
    assert result["loc_by_layer"] == {}


def test_excludes_webui(nested_shipwright: Path) -> None:
    result = introspect_folders(nested_shipwright, excludes={"webui"})
    for layer in result["layers"]:
        for path in layer["paths"]:
            assert not path.startswith("webui")


@pytest.mark.covers("FR-01.13")
def test_loc_is_counted_for_a_project_that_lives_under_a_skipped_folder_name(tmp_path: Path) -> None:
    """A checkout under build/ or dist/ keeps its lines of code; a build/ folder BELOW the project is still ignored."""
    root = tmp_path / "build" / "app"
    (root / "api").mkdir(parents=True)
    (root / "api" / "main.py").write_text("a = 1\nb = 2\n", encoding="utf-8")
    (root / "api" / "build").mkdir()
    (root / "api" / "build" / "gen.py").write_text("x = 1\ny = 2\nz = 3\n", encoding="utf-8")
    result = introspect_folders(root)
    assert sum(result["loc_by_layer"].values()) == 2
