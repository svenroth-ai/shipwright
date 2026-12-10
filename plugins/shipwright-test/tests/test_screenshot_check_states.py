"""screenshot_check on a served board: screens that are STATES of one page (``steps``) and a capture that survives the app's CSP (E5, F2/F3)."""

import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "lib"))
import screenshot_check as sc  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.06")

NODE_MODULES = os.environ.get("SHIPWRIGHT_PLAYWRIGHT_NODE_MODULES", "")
_HAVE = bool(shutil.which("node") and NODE_MODULES and (Path(NODE_MODULES) / "playwright").is_dir())
needs_browser = pytest.mark.skipif(not _HAVE, reason="set SHIPWRIGHT_PLAYWRIGHT_NODE_MODULES to a node_modules dir with playwright + Chromium installed")

CSS = "body{margin:0;font-family:Arial}.q{height:300px;background:#123}"  # served as /app.css: the CSP blocks inline style attributes
QUEUE = ('<!doctype html><head><link rel="stylesheet" href="/app.css"></head><body><input id="q"><button id="tab-queue">Queue</button>'
         '<main id="pane"><h1>Board</h1></main><script src="/app.js"></script></body>')
APP_JS = ("function q(){document.getElementById('pane').innerHTML='<h1>Queue</h1><div class=\"q\">queue</div>'}"
          "document.getElementById('tab-queue').onclick=function(){localStorage.setItem('tab','q');q()};"
          "if(localStorage.getItem('tab')==='q')q();")  # the board remembers its tab, like real ones do
# the design screen of the Queue state: the same page after the click, styled inline (a file:// page has no /app.css)
QUEUE_STATE = ('<!doctype html><body style="margin:0;font-family:Arial"><input id="q"><button id="tab-queue">Queue</button>'
               '<main id="pane"><h1>Queue</h1><div style="height:300px;background:#123">queue</div></main></body>')


def project(tmp_path, entries):
    root = tmp_path / "proj"
    designs = root / ".shipwright" / "designs"
    (designs / "uploads").mkdir(parents=True)
    (designs / sc.MARKER).write_text("{}", encoding="utf-8")
    (designs / "uploads" / "04-queue.html").write_text(QUEUE_STATE, encoding="utf-8")
    (designs / "screen-routes.json").write_text(json.dumps({"screens": entries}), encoding="utf-8")
    return root


# ---- unit level (in-process, capture replaced) ----

def test_steps_ride_on_the_built_job_only(tmp_path, monkeypatch):
    steps = [{"click": "#tab-queue"}, {"fill": ["#q", "x"]}, {"wait_for": ".card"}]
    root = project(tmp_path, [{"mockup": "04-queue.html", "route": "/", "steps": steps}])
    seen = {}
    monkeypatch.setattr(sc, "_capture", lambda r, jobs, t: seen.update(jobs=jobs) or "stub")
    r = sc.run_screenshot_check(root, base_url="http://h")
    approved, built = seen["jobs"]
    assert "steps" not in approved and built["steps"] == steps and built["url"] == "http://h/"
    assert r["screens"][0]["steps"] == steps  # recorded as evidence


@pytest.mark.parametrize("steps", ["click", [{"hover": "a"}], [{"click": 1}], [{"fill": ["only-selector"]}], ["click"], [{"click": "a", "wait_for": "b"}], {}, "", [{"click": ""}], [{"fill": [1, 2]}], [{"fill": ["#q", True]}], [{"fill": ["#q", float("nan")]}], [{"wait_for": "a"}] * 11])
def test_malformed_steps_are_an_error_not_a_pass(tmp_path, steps):
    root = project(tmp_path, [{"mockup": "04-queue.html", "route": "/", "steps": steps}])
    r = sc.run_screenshot_check(root, base_url="http://h", capture=False)
    assert r["status"] == "error" and "04-queue.html" in r["screens"][0]["error"]


def test_capture_script_injects_nothing_into_the_page():
    """A cheap tripwire; the behavioural proof is the real-Chromium CSP test below."""
    js = (Path(sc.__file__).parent / "screenshot_capture.mjs").read_text(encoding="utf-8")
    assert "addStyleTag" not in js and "addScriptTag" not in js and 'animations: "disabled"' in js


@pytest.mark.covers("FR-01.11/AC160")
@pytest.mark.skipif(not shutil.which("node"), reason="Node is required for the screenshot worker")
def test_mockup_reader_checks_reads_and_closes_one_handle():
    reader = Path(sc.__file__).with_name("read_mockup_asset.mjs").as_uri()
    subprocess.run(["node", "--input-type=module", "-e", r"""
        import assert from 'node:assert/strict';
        const {readMockupAsset} = await import(process.argv[1]);
        for (const platform of ['linux', 'win32']) {
          for (const valid of [true, false]) {
            const calls = [];
            const path = '/design/screen.html';
            const info = {isFile: () => true, size: 2n, dev: 1n, ino: 4n};
            const fs = {
              constants: platform === 'linux' ? {O_RDONLY: 0, O_NOFOLLOW: 4, O_NONBLOCK: 8} : {O_RDONLY: 0},
              openSync: (p, flags) => { calls.push('open'); assert.equal(p, path); assert.equal(flags, platform === 'linux' ? 12 : 0); return 17; },
              fstatSync: fd => { calls.push('inspect'); assert.equal(fd, 17); return info; },
              lstatSync: p => { assert.equal(p, path); return {...info, ino: valid ? 4n : 5n}; },
              realpathSync: p => { assert.equal(p, platform === 'linux' ? '/proc/self/fd/17' : path); return valid ? path : path + '.changed'; },
              readSync: (fd, buffer, offset) => { calls.push('read'); assert.equal(fd, 17); return offset ? 0 : buffer.write('OK'); },
              closeSync: fd => { calls.push('close'); assert.equal(fd, 17); },
            };
            if (valid) {
              assert.equal(readMockupAsset(path, fs, platform).toString(), 'OK');
              assert.deepEqual(calls, ['open', 'inspect', 'read', 'read', 'close']);
            } else {
              assert.throws(() => readMockupAsset(path, fs, platform), /changed during open/);
              assert.deepEqual(calls, ['open', 'inspect', 'close']);
            }
          }
        }
    """, reader], check=True, timeout=15)


# ---- real Chromium ----

@pytest.fixture
def board():
    """A served board: one route, its Queue tab is a state; every response carries a strict CSP (no inline style, own-origin script)."""
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            kind = {"/app.js": ("text/javascript", APP_JS), "/app.css": ("text/css", CSS)}.get(self.path, ("text/html", QUEUE))
            self.send_response(200)
            self.send_header("Content-Type", kind[0])
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'")
            self.end_headers()
            self.wfile.write(kind[1].encode())

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


@needs_browser
@pytest.mark.integration
def test_csp_restricted_board_is_captured_and_a_state_is_reached(tmp_path, board, monkeypatch):
    monkeypatch.setenv("NODE_PATH", NODE_MODULES)
    root = project(tmp_path, [{"mockup": "04-queue.html", "route": "/", "steps": [{"fill": ["#q", ""]}, {"click": "#tab-queue"}, {"wait_for": "div"}]}])
    r = sc.run_screenshot_check(root, base_url=board)
    assert "capture_error" not in r, r  # F3: the injected <style> used to be blocked by the page's CSP
    assert r["screens"][0]["status"] == "pass", r["screens"]  # F2: the Queue state was reached, so it equals the Queue design screen
    # control: the same screen WITHOUT steps is the initial Board state and must not match
    entries = json.loads((root / ".shipwright" / "designs" / "screen-routes.json").read_text(encoding="utf-8"))
    del entries["screens"][0]["steps"]
    (root / ".shipwright" / "designs" / "screen-routes.json").write_text(json.dumps(entries), encoding="utf-8")
    assert sc.run_screenshot_check(root, base_url=board)["screens"][0]["status"] == "fail"


@needs_browser
@pytest.mark.integration
def test_a_step_that_cannot_run_fails_the_screen_with_its_number(tmp_path, board, monkeypatch):
    monkeypatch.setenv("NODE_PATH", NODE_MODULES)
    root = project(tmp_path, [{"mockup": "04-queue.html", "route": "/", "steps": [{"wait_for": "#tab-queue"}, {"click": "#no-such-tab"}]}])
    r = sc.run_screenshot_check(root, base_url=board, timeout=120)
    assert r["status"] == "error" and "step 2" in r["capture_error"] and "no-such-tab" in r["capture_error"], r


@needs_browser
@pytest.mark.integration
def test_one_screens_saved_state_does_not_reach_the_next_screen(tmp_path, board, monkeypatch):
    monkeypatch.setenv("NODE_PATH", NODE_MODULES)
    root = project(tmp_path, [{"mockup": "04-queue.html", "route": "/", "steps": [{"click": "#tab-queue"}]},
                              {"mockup": "05-queue-again.html", "route": "/"}])  # no steps: must show the default tab, not the remembered one
    (root / ".shipwright" / "designs" / "uploads" / "05-queue-again.html").write_text(QUEUE_STATE, encoding="utf-8")
    r = sc.run_screenshot_check(root, base_url=board)
    assert [s["status"] for s in r["screens"]] == ["pass", "fail"], r["screens"]
