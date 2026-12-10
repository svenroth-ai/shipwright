"""The capture worker consumes actual PNGs; standalone tests need no installed browser."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import iterate_visual_capture as visual  # noqa: E402
from png_fixtures import blank, dashboard, write_png  # noqa: E402


@pytest.mark.covers("FR-01.11/AC159", "FR-01.11/AC160")
def test_worker_compares_responsive_output_and_observes_console(tmp_path, monkeypatch):
    design = tmp_path / "design.html"
    design.write_text("<main>Board design</main>", encoding="utf-8")
    manifest = {"screens": [{"id": "board", "route": "/board", "entry_route": "/entry",
                             "state": "Populated", "ready": "main", "mockup": design.name}]}

    def worker(root, jobs, job_file, timeout):
        built, mockup = jobs
        assert built["url"] == "http://127.0.0.1:3000/entry"
        assert built["expectedUrl"] == "http://127.0.0.1:3000/board"
        assert built["observeConsole"] and built["ready"] == "main"
        assert built["viewport"] == mockup["viewport"] == {"width": 320, "height": 200}
        assert Path(mockup["mockupFile"]) == design
        write_png(Path(built["out"]), dashboard())
        write_png(Path(mockup["out"]), dashboard())
        return {"ok": True, "consoleErrors": {built["out"]: 0},
                "mockupInputs": {mockup["out"]: {str(design): visual._sha(design)}}}

    monkeypatch.setattr(visual, "capture_jobs", worker)
    manifest_file = tmp_path / "manifest.json"
    manifest_file.write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["iterate_visual_capture.py", "--cwd", str(tmp_path),
                                    "--manifest", str(manifest_file), "--base-url", "http://127.0.0.1:3000",
                                    "--output", str(tmp_path), "--viewports", '{"desktop":[320,200]}'])
    assert visual.main() == 0
    result = visual.capture_iterate(tmp_path, manifest, "http://127.0.0.1:3000", tmp_path, {"desktop": (320, 200)})
    shot = result["screens"][0]["shots"]["desktop"]
    assert shot["distance"] == 0 and shot["console_errors"] == 0
    assert result["mockup_inputs"][result["files"]["board"]["desktop"]["mockup"]]


@pytest.mark.covers("FR-01.11/AC159")
@pytest.mark.parametrize("wrong", ["no browser", "blank screen"])
def test_worker_cannot_claim_missing_or_empty_screens(tmp_path, monkeypatch, wrong):
    manifest = {"screens": [{"id": "board", "route": "/board", "state": "Populated", "ready": "main"}]}

    def worker(root, jobs, job_file, timeout):
        if wrong == "no browser":
            return {"ok": False, "error": "no browser"}
        write_png(Path(jobs[0]["out"]), blank())
        return {"ok": True}

    monkeypatch.setattr(visual, "capture_jobs", worker)
    with pytest.raises(ValueError, match="no browser|blank or the wrong size"):
        visual.capture_iterate(tmp_path, manifest, "http://localhost:3000", tmp_path, {"desktop": (320, 200)})
