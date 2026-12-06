"""SCN-02: a small product goes from a description through every phase to a running app (intent pyramid U8c).

The scenario test of the release suite for the pipeline. It plays the whole run through the real orchestrator CLI, the real phase
validators and canon checks, with canned phase outputs and a real (loopback) fetch of the built app: ``shared/testkit/pipeline_scenario.py``.
It replaces the 10 h run as the release-level pipeline check; the 10 h run stays on demand.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "shared" / "testkit"))
import pipeline_scenario as ps  # noqa: E402

GOLDEN = Path(__file__).resolve().parent / "golden" / "scn02_simple_pipeline.trace.json"
BUDGET_SECONDS = 10 * 60  # brief section 7 / U8c: the simple pipeline stays under 10 minutes

pytestmark = [pytest.mark.integration, pytest.mark.scenario("SCN-02"), pytest.mark.covers("FR-01.01/AC40")]


@pytest.fixture(scope="module")
def traced(tmp_path_factory) -> dict:
    project = tmp_path_factory.mktemp("scn02") / "project"
    started = time.monotonic()
    trace = ps.drive(project)
    return {"trace": trace, "project": project, "seconds": time.monotonic() - started}


def test_a_described_product_reaches_a_complete_run_through_every_phase_in_order(traced):
    trace = traced["trace"]
    assert [s["phase"] for s in trace["steps"]] == list(ps.EXPECTED_PHASES)
    assert all(s["gate"] == "pass" and s["exit"] == 0 for s in trace["steps"]), trace["steps"]
    assert trace["run_status"] == "complete"
    assert [t[2] for t in trace["tasks"]] == ["done"] * len(ps.EXPECTED_PHASES)


def test_the_trace_equals_the_committed_golden_trace(traced):
    assert traced["trace"] == json.loads(GOLDEN.read_text(encoding="utf-8")), (
        "the simple pipeline changed: if that is intended, renew the golden with "
        "'uv run shared/testkit/pipeline_scenario.py integration-tests/golden/scn02_simple_pipeline.trace.json'")


def test_the_app_that_comes_out_runs_and_shows_both_requirements(traced):
    status, page = ps.serve_and_fetch(traced["project"] / "app")
    assert status == 200
    for fr, _name, _key in ps.FRS:
        assert f'data-fr="{fr}"' in page
    results = json.loads((traced["project"] / "shipwright_test_results.json").read_text(encoding="utf-8"))
    assert results["smoke"] == {"status": "pass", "http_status": 200} and results["unit"]["failed"] == 0


def test_every_requirement_reaches_the_screen_the_plan_and_the_release_notes(traced):
    project = traced["project"]
    manifest = (project / ".shipwright" / "designs" / "design-manifest.md").read_text(encoding="utf-8")
    plan = (project / ".shipwright" / "planning" / ps.SPLIT / "plan.md").read_text(encoding="utf-8")
    spec = (project / ".shipwright" / "planning" / ps.SPLIT / "spec.md").read_text(encoding="utf-8")
    for fr, _name, _key in ps.FRS:
        assert fr in spec and fr in manifest and fr in plan
    assert "[0.1.0]" in (project / "CHANGELOG.md").read_text(encoding="utf-8")


def test_a_broken_app_fails_the_smoke_test_and_the_gate_stops_the_run_before_the_release_notes(tmp_path):
    def break_the_app(phase: str, project: Path) -> None:
        if phase == "test":
            (project / "app" / "index.html").write_text("<html><body>nothing here</body></html>\n", encoding="utf-8")

    project = tmp_path / "broken"
    ps.start(project)
    rows = []
    for _ in range(len(ps.EXPECTED_PHASES) + 3):  # a run that never ends is a red test, not a hang
        if (row := ps.step(project, tamper=break_the_app)) is None:
            break
        rows.append(row)
        if row["gate"] != "pass":
            break
    assert [r["phase"] for r in rows][-1] == "test" and rows[-1]["gate"] == "phase_gate_failed"
    assert any("Smoke test failed" in i["message"] for i in rows[-1]["_apply"]["issues"])
    config = json.loads((project / "shipwright_run_config.json").read_text(encoding="utf-8"))
    assert config["status"] != "complete" and not any(t["phase"] == "changelog" for t in config["phase_tasks"])


def test_the_run_stays_inside_the_ten_minute_budget_and_the_app_is_served_on_loopback(traced):
    assert traced["seconds"] < BUDGET_SECONDS
    status, _page = ps.serve_and_fetch(traced["project"] / "app")
    assert status == 200  # served on 127.0.0.1 only: serve_and_fetch binds the loopback address and bypasses any proxy
