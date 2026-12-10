"""Resolve the selected design, including Artifact HTML renditions, before capture."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "lib"))
from iterate_visual_capture import _screen_inputs  # noqa: E402


@pytest.mark.covers("FR-01.11/AC160")
def test_resolves_local_shipwright_and_artifact_html(tmp_path):
    public = tmp_path / "spec-assets" / "comparison.htm"
    public.parent.mkdir()
    public.write_text("<main>Explicit design</main>", encoding="utf-8")
    designs = tmp_path / ".shipwright" / "designs"
    screen = designs / "screens" / "board.html"
    screen.parent.mkdir(parents=True)
    screen.write_text("<main>Shipwright board</main>", encoding="utf-8")
    (designs / "screen-routes.json").write_text(json.dumps({"screens": [{"mockup": "board.html", "route": "/board"}]}), encoding="utf-8")
    base = {"id": "board", "route": "/board", "state": "test data", "ready": "main"}

    assert _screen_inputs(tmp_path, {"screens": [base]})[0][1] == screen
    assert _screen_inputs(tmp_path, {"screens": [{**base, "mockup": "spec-assets/comparison.htm"}]})[0][1] == public
    artifact = {**base, "mockup": "https://claude.ai/code/artifact/b0000000-d000-4000-8000-000000000000"}
    assert _screen_inputs(tmp_path, {"screens": [{**artifact, "artifact_html": str(public)}]})[0][1] == public
    with pytest.raises(ValueError, match="design could not be compared.*no authorized local HTML"):
        _screen_inputs(tmp_path, {"screens": [artifact]})
    with pytest.raises(ValueError, match="design could not be compared.*missing"):
        _screen_inputs(tmp_path, {"screens": [{**base, "mockup": "missing.html"}]})
    assert _screen_inputs(tmp_path, {"screens": [{**base, "route": "/other"}]})[0][1] is None


@pytest.mark.covers("FR-01.11/AC160")
def test_qualified_shipwright_reference_never_falls_back_by_basename(tmp_path):
    designs = tmp_path / ".shipwright" / "designs"
    screen = designs / "screens" / "board.html"
    screen.parent.mkdir(parents=True)
    screen.write_text("<main>Wrong design</main>", encoding="utf-8")
    (designs / "screen-routes.json").write_text(json.dumps({"screens": [
        {"mockup": "archive/board.html", "route": "/board"},
    ]}), encoding="utf-8")
    manifest = {"screens": [{"id": "board", "route": "/board", "state": "populated", "ready": "main"}]}
    with pytest.raises(ValueError, match="design could not be compared.*missing"):
        _screen_inputs(tmp_path, manifest)
    selected = designs / "archive" / "board.html"
    selected.parent.mkdir()
    selected.write_text("<main>Right design</main>", encoding="utf-8")
    assert _screen_inputs(tmp_path, manifest)[0][1] == selected


@pytest.mark.covers("FR-01.11/AC160")
@pytest.mark.parametrize("entries", [
    {"board.html": "/board"},
    [{"mockup": "board.html", "route": "/board", "sample_route": ["/board"]}],
])
def test_malformed_shipwright_route_map_is_not_no_design(tmp_path, entries):
    routes = tmp_path / ".shipwright/designs/screen-routes.json"
    routes.parent.mkdir(parents=True)
    routes.write_text(json.dumps({"screens": entries}), encoding="utf-8")
    manifest = {"screens": [{"id": "board", "route": "/board", "state": "populated", "ready": "main"}]}
    with pytest.raises(ValueError, match="design could not be compared.*malformed"):
        _screen_inputs(tmp_path, manifest)


@pytest.mark.covers("FR-01.11/AC159")
def test_screen_state_cannot_be_omitted(tmp_path):
    with pytest.raises(ValueError, match="visible ready selector"):
        _screen_inputs(tmp_path, {"screens": [{"id": "board", "route": "/board", "state": "populated"}]})
