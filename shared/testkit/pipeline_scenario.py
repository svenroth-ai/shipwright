"""SCN-02, the simple pipeline: a tiny product goes from a description to a running app, with no model and no long run.

The scenario of ``intent.md``: "You describe a new product, and Shipwright takes it through requirements, design,
planning, build, test and release notes until a running app comes out." This harness plays it end to end in seconds:

* the product is one screen and two requirements (a greeting and a click counter), one split, ``01-app``;
* every phase goes through the REAL orchestrator CLI (``single-session-next`` / ``single-session-apply``: the surface the
  master drives) over the real phase validators and canon checks, so a phase that leaves a broken artifact stops the run;
* the phase-runner is canned: ``minimal_valid_project.write_phase`` leaves what a well-behaved phase leaves on disk, and
  this module adds what makes the product this product (the two requirements, the screen, the app itself);
* the test phase is real where it is cheap: it serves the built app on the loopback interface and fetches the page, and the
  smoke result the gate reads is what that fetch saw (a broken app is a failed smoke test, which the gate refuses);
* what comes out is a **trace** (:func:`drive`): phase, split, gate answer and artifacts of every step, normalized so two
  runs of the same behaviour are equal; the committed golden trace pins it.

What it does not prove: that a model can write the phase outputs. That stays with the on-demand 10 h run (brief section 7).
Standard library only apart from the testkit next to it (ADR-044); the orchestrator is a subprocess.
"""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any, Callable

import minimal_valid_project as mvp

REPO_ROOT = Path(__file__).resolve().parents[2]
ORCHESTRATOR = REPO_ROOT / "plugins" / "shipwright-run" / "scripts" / "lib" / "orchestrator.py"
SPLIT = "01-app"
FRS = (("FR-01.01", "Greeting", "greeting"), ("FR-01.02", "Click counter", "counter"))
EXPECTED_PHASES = ("project", "design", "plan", "build", "test", "changelog", "deploy")

_APP = (
    "<!DOCTYPE html>\n<html><head><title>Hello</title></head><body>\n"
    '<h1 data-fr="FR-01.01" id="greeting">Hello</h1>\n'
    '<button data-fr="FR-01.02" id="counter" onclick="this.dataset.n=(+this.dataset.n||0)+1;'
    "this.textContent='Clicks: '+this.dataset.n\">Clicks: 0</button>\n</body></html>\n"
)


def _spec() -> str:
    rows = "".join(f"| {fr} | Core | {name} | Must | The page shows the {key}. | interview | unit |\n" for fr, name, key in FRS)
    body = "".join(
        f"### {fr} — {name}\n\n#### Acceptance Criteria\n- (E) Given the page is open, when it loads, then the {key} is shown.\n\n"
        for fr, name, key in FRS)
    return ("## 2. Functional Requirements\n\n| ID | Area | Name | Priority | Description | Basis | Layers |\n"
            f"|---|---|---|---|---|---|---|\n{rows}\n{body}")


def _frs() -> str:
    return ", ".join(fr for fr, _n, _k in FRS)


def _enrich(project: Path, phase: str) -> list[str]:
    """What makes the canned phase output this product's: two requirements, one screen linking both, the app. Returns the
    artifacts it added (a phase-runner names what it wrote)."""
    if phase == "project":
        mvp._write(project / ".shipwright" / "planning" / SPLIT / "spec.md", _spec())
        traces = project / ".shipwright" / "planning" / "grill-traces"
        (traces / "login.json").unlink()  # the fixture's own requirement is not this product's
        for _fr, name, _key in FRS:  # one grill trace per requirement, keyed by the slug of its name (canon fr_trace_coverage)
            slug = name.lower().replace(" ", "-")
            mvp._write(traces / f"{slug}.json", json.dumps(mvp.trace(slug), indent=2))
    elif phase == "design":
        designs = project / ".shipwright" / "designs"
        (designs / "screens" / "01-login.html").unlink()
        mvp._write(designs / "screens" / "01-home.html",
                   f"<!-- Requirements: {_frs()} -->\n<html><body><h1>Hello</h1><button>Clicks: 0</button></body></html>\n")
        mvp._write(designs / "design-manifest.md", "# Design Manifest\n\n## Screens\n\n| # | File | Linked FRs |\n|---|---|---|\n"
                   f"| 1 | screens/01-home.html | {_frs()} |\n")
        return [".shipwright/designs/screens/01-home.html"]
    elif phase == "plan":
        plan = project / ".shipwright" / "planning" / SPLIT / "plan.md"
        plan.write_text(plan.read_text(encoding="utf-8").replace("Covers FR-01.01.", f"Covers {_frs()}."), encoding="utf-8")
        section = plan.parent / "sections" / f"{mvp.SECTION}.md"
        section.write_text(section.read_text(encoding="utf-8").replace("Requirements: FR-01.01", f"Requirements: {_frs()}"),
                           encoding="utf-8")
    elif phase == "build":
        mvp._write(project / "app" / "index.html", _APP)
        return ["app/index.html"]
    return []


def serve_and_fetch(app_dir: Path, path: str = "/") -> tuple[int, str]:
    """Serve ``app_dir`` on 127.0.0.1 (an ephemeral port, nothing leaves the machine) and fetch one page."""
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a: Any, **k: Any) -> None:
            super().__init__(*a, directory=str(app_dir), **k)

        def log_message(self, *_a: Any) -> None:
            return None

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # loopback only: never through a proxy
        with opener.open(f"http://127.0.0.1:{server.server_address[1]}{path}", timeout=10) as reply:
            return reply.status, reply.read().decode("utf-8")
    except OSError as exc:
        return 0, str(exc)
    finally:
        server.shutdown()
        server.server_close()


def run_tests(project: Path) -> dict[str, Any]:
    """The canned test phase's real part: the page of the running app names every requirement; the result file says so."""
    try:
        status, page = serve_and_fetch(project / "app")
    except OSError:
        status, page = 0, ""
    missing = [fr for fr, _n, _k in FRS if f'data-fr="{fr}"' not in page]
    passed = len(FRS) - len(missing)
    results = {"mode": "pipeline", "unit": {"total": len(FRS), "passed": passed, "failed": len(missing)},
               "smoke": {"status": "pass" if status == 200 and not missing else "fail", "http_status": status},
               "e2e": {"skipped": True, "reason": "the product is one static page; the smoke fetch is its browser check"}}
    mvp._write_json(project / "shipwright_test_results.json", results)
    return results


def _cli(project: Path, *args: str) -> tuple[int, dict]:
    env = {k: v for k, v in os.environ.items() if k != "AIKIDO_CLIENT_ID" and not k.startswith(("SHIPWRIGHT_", "CLAUDE"))}  # the trace depends on the harness only
    env["PYTEST_CURRENT_TEST"] = "pipeline_scenario"  # the legacy root layout minimal_valid_project writes, whoever starts the harness
    proc = subprocess.run([sys.executable, str(ORCHESTRATOR), *args, "--project-root", str(project)],
                          capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
    if proc.returncode not in (0, 1, 2):
        raise RuntimeError(f"orchestrator {args[0]} crashed ({proc.returncode}): {proc.stderr[-500:]}{proc.stdout[-500:]}")
    try:
        return proc.returncode, json.loads(proc.stdout)
    except ValueError as exc:
        raise RuntimeError(f"orchestrator {args[0]} printed no JSON ({proc.returncode}): {proc.stderr[-500:]}{proc.stdout[-500:]}") from exc


def start(project: Path, autonomy: str = "guided") -> None:
    project.mkdir(parents=True, exist_ok=True)
    code, cfg = _cli(project, "write-config", "--scope", "full_app", "--profile", "supabase-nextjs",
                     "--autonomy", autonomy, "--mode", "single_session")
    if code != 0 or cfg.get("mode") != "single_session":
        raise RuntimeError(f"write-config refused: {cfg}")


def step(project: Path, *, tamper: Callable[[str, Path], None] | None = None) -> dict[str, Any] | None:
    """One phase: ``next``, the canned phase-runner, ``apply``. ``None`` when the run is complete; else the step's trace row
    plus the raw answer under ``_apply`` (the harness's own tests read it; :func:`drive` drops it). ``tamper(phase, project)``
    runs after the phase-runner wrote its output, so a test can break one artifact and watch the gate."""
    code, out = _cli(project, "single-session-next")
    if out.get("action") == "complete":
        return None
    if out.get("action") != "dispatch":
        raise RuntimeError(f"the run did not dispatch: {out}")
    disp = out["dispatch"]
    phase, split = disp["phase"], disp.get("splitId")
    artifacts = mvp.write_phase(project, phase, split, splits=(SPLIT,))
    added = _enrich(project, phase)
    artifacts = [a for a in artifacts if (project / a).exists()] + added
    if tamper:
        tamper(phase, project)
    if phase == "test":
        run_tests(project)
    payload: dict[str, Any] = {"ok": True, "phase": phase, "summary": f"{phase} done", "artifacts": artifacts}
    if split:
        payload["splitId"] = split
    result = project / f".result-{disp['phaseTaskId']}.json"
    result.write_text(json.dumps(payload), encoding="utf-8")
    code, applied = _cli(project, "single-session-apply", "--phase-task-id", disp["phaseTaskId"], "--session-uuid",
                         disp["sessionUuid"], "--version", str(disp["version"]), "--result-json", str(result))
    gate = applied.get("gate") if isinstance(applied.get("gate"), dict) else applied
    return {"phase": phase, "split": split, "exit": code, "gate": gate.get("result", applied.get("reason", "?")),
            "artifacts": sorted(a.replace("\\", "/") for a in artifacts), "_apply": applied}


def drive(project: Path) -> dict[str, Any]:
    """The whole scenario: start the run, play every phase, return the normalized trace (see the module docstring)."""
    start(project)
    steps: list[dict[str, Any]] = []
    for _ in range(len(EXPECTED_PHASES) + 3):  # a run that never ends is a red test, not a hang
        if (row := step(project)) is None:
            break
        steps.append({k: v for k, v in row.items() if k != "_apply"})
        if row["gate"] != "pass":
            break
    else:
        raise RuntimeError("the run did not complete within the step cap")
    config = json.loads((project / "shipwright_run_config.json").read_text(encoding="utf-8"))
    events = [(e.get("type"), e.get("phase") or e.get("source")) for e in mvp.read_events(project)]
    return {"schema": 1, "steps": steps, "run_status": config.get("status"),
            "tasks": [[t["phase"], t.get("splitId"), t["status"]] for t in config.get("phase_tasks", [])],
            "events": sorted({f"{t}:{p}" for t, p in events if t and p}),
            "app": {"files": sorted(p.relative_to(project / "app").as_posix() for p in (project / "app").rglob("*") if p.is_file())}}


if __name__ == "__main__":  # python pipeline_scenario.py WRITE_GOLDEN_TO.json: the one way the committed golden trace is renewed
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        Path(sys.argv[1]).write_text(json.dumps(drive(Path(tmp) / "project"), indent=2) + "\n", encoding="utf-8")
