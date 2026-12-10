"""Drive the visual receipt CLI against a Git fixture and capture-worker response."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lib.iterate_visual_evidence import VIEWPORTS, evidence_digest
from tools import iterate_visual as visual, visual_review_host as host

SCRIPT_ROOT = Path(__file__).resolve().parents[1] / "scripts"
SCRIPT = SCRIPT_ROOT / "tools/iterate_visual.py"
RUN = "iterate-2026-12-10-visual-cli"


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()


def _invoke(root, *args, status=0):
    proc = subprocess.run([sys.executable, str(SCRIPT), "--project-root", str(root), "--run-id", RUN, *args],
                          capture_output=True, text=True, check=False, timeout=30)
    assert proc.returncode == status, (proc.stdout, proc.stderr)
    return json.loads(proc.stdout)


def _write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def app(tmp_path):
    _git(tmp_path, "init", "-b", "main")
    _git(tmp_path, "config", "user.name", "Fixture")
    _git(tmp_path, "config", "user.email", "fixture@example.test")
    (tmp_path / ".gitignore").write_text(".shipwright/runtime/\n", encoding="utf-8")
    page = tmp_path / "index.html"
    page.write_text("<main>Home</main>", encoding="utf-8")
    _git(tmp_path, "add", ".gitignore", page.name)
    _git(tmp_path, "-c", "commit.gpgsign=false", "commit", "-m", "base")
    _git(tmp_path, "switch", "-c", "iterate/visual")
    page.write_text("<main>Revised home</main>", encoding="utf-8")
    bundle_dir = tmp_path / ".shipwright/runtime"
    bundle_dir.mkdir(parents=True)
    return tmp_path, bundle_dir


@pytest.mark.covers("FR-01.11/AC159", "FR-01.11/AC160")
def test_recorded_receipt_covers_capture_and_detects_stale_design(app, monkeypatch, capsys):
    root, work = app

    def run(*args, status=0):
        monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--project-root", str(root), "--run-id", RUN, *args])
        assert visual.main() == status
        return json.loads(capsys.readouterr().out)
    manifest = work / "manifest.json"
    _write(manifest, {"screens": [{"id": "home", "mockup": "demo.html"}]})
    declared = run("declare", "--manifest", str(manifest))
    assert (root / declared["declared"]).is_file()
    scope = _invoke(root, "scope")
    assert scope["frontend"] and scope["review_required"]
    source = work / "demo.html"
    source.write_text("<main>Demo</main>", encoding="utf-8")
    screen = {"id": "home", "route": "/", "state": "Home", "design": True, "shots": {},
              "design_ref": hashlib.sha256(source.name.encode()).hexdigest()}
    bundle = {"capture": {"schema_version": 1, "run_id": RUN, "revision": scope["revision"], "screens": [screen]},
              "files": {"home": {}}, "mockup_inputs": {}}
    for view, (width, _) in VIEWPORTS.items():
        pair = bundle["files"]["home"][view] = {}
        shot = screen["shots"][view] = {"width": width, "console_errors": 0, "distance": 0.05}
        for side in ("built", "mockup"):
            path = work / f"{view}-{side}.png"
            path.write_bytes(f"fixture evidence: {view} {side}".encode())
            shot[side] = hashlib.sha256(path.read_bytes()).hexdigest()
            pair[side] = str(path)
        bundle["mockup_inputs"][pair["mockup"]] = {str(source): hashlib.sha256(source.read_bytes()).hexdigest()}
    visual._check_mockup_inputs(root, bundle, recording=False)
    bundle_file, review_file = work / "bundle.json", work / "review.json"
    _write(bundle_file, bundle)
    _write(review_file, {"digest": evidence_digest(bundle["capture"]), "verdict": "approve", "scope": "One page",
                         "screens": {"home": {view: {"layout": "One column", "usability": "Text fits",
                                                        "differences": "Heading differs"} for view in VIEWPORTS}}})
    args = ("record", "--bundle", str(bundle_file), "--review", str(review_file))
    assert run(*args)["verdict"] == "approve"
    _git(root, "add", ".")
    _git(root, "-c", "commit.gpgsign=false", "commit", "-m", "record capture")
    assert run("check")["ok"] and _invoke(root, "check")["ok"]
    monkeypatch.setattr(sys, "argv", ["visual_review_host.py", "--project-root", str(root),
                                     "--base", _git(root, "rev-parse", "main"), "--head", _git(root, "rev-parse", "HEAD")])
    assert host.main() == 0
    assert json.loads(capsys.readouterr().out)["required"]
    source.write_text("<main>New template</main>", encoding="utf-8")
    assert "design input changed" in run(*args, status=2)["error"]


@pytest.mark.covers("FR-01.11/AC159")
@pytest.mark.parametrize("errors", [0, 1])
def test_capture_observes_worker_result_and_only_stops_its_server(app, monkeypatch, capsys, errors):
    root, work = app
    manifest = work / "manifest.json"
    _write(manifest, {"screens": [{"id": "home", "route": "/", "state": "Home", "ready": "main"}]})
    services = {"local": {"pid": 12345}}
    stopped = []
    monkeypatch.setattr(visual, "cmd_start", lambda root, profile: {
        "started_by_us": True, "url": "http://127.0.0.1:3000", "services": services,
    })
    monkeypatch.setattr(visual, "_load_state", lambda root: {"services": services})
    monkeypatch.setattr(visual, "cmd_stop", stopped.append)

    def worker(argv, **kwargs):
        assert argv[0] == sys.executable and kwargs["cwd"] == root
        output = Path(argv[argv.index("--output") + 1])
        assert output.is_relative_to(work)
        input_file = Path(argv[argv.index("--manifest") + 1])
        assert json.loads(input_file.read_text(encoding="utf-8")) == json.loads(manifest.read_text(encoding="utf-8"))
        captures = {view: {"width": size[0], "built": "a" * 64, "console_errors": errors}
                    for view, size in VIEWPORTS.items()}
        data = {"screens": [{"id": "home", "design": False, "shots": captures}], "files": {}, "structure": {}}
        return subprocess.CompletedProcess(argv, 0, json.dumps(data), "")

    class CaptureWorker:
        TimeoutExpired = subprocess.TimeoutExpired
        run = staticmethod(worker)

    monkeypatch.setattr(visual, "subprocess", CaptureWorker)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "--project-root", str(root), "--run-id", RUN, "capture",
                                     "--test-plugin-root", str(root), "--manifest", str(manifest)])
    assert visual.main() == (2 if errors else 0)
    payload = json.loads(capsys.readouterr().out)
    assert stopped == [root]
    if errors:
        assert "console errors" in payload["error"] and not list(work.rglob("capture.json"))
    else:
        capture = json.loads(Path(payload["bundle"]).read_text(encoding="utf-8"))
        assert capture["digest"] == evidence_digest(capture["capture"])
        assert capture["capture"]["screens"][0]["shots"].keys() == VIEWPORTS.keys()
