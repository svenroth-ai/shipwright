"""The reference replay of S1 to S5: the promises hold and the trace equals the committed one."""

from __future__ import annotations

import itertools
import json
import subprocess
import sys

import golden_trace as gt
import pytest

from . import PLUGIN_ROOT, launcher, oracle
from .scenarios import SCENARIOS

pytestmark = pytest.mark.covers("FR-01.18")


def test_every_scenario_of_the_definition_is_played():
    definition = json.loads((PLUGIN_ROOT / "conversion_definition.json").read_text(encoding="utf-8"))
    assert [s["id"] for s in definition["scenarios"]] == list(SCENARIOS) == ["S1", "S2", "S3", "S4", "S5"]


@pytest.mark.parametrize("sid", ["S1", "S2", "S3", "S4", "S5"])
def test_replay_keeps_the_promises(sid, outcome_of):
    results = outcome_of(sid).results
    assert {label: r.exit_code for label, r in results.items()} == {
        run["label"]: run["exit"] for run in SCENARIOS[sid].runs}
    oracle.judge(sid, SCENARIOS[sid].acs, results)


@pytest.mark.parametrize("sid", ["S1", "S2", "S3", "S4", "S5"])
def test_replay_equals_the_committed_trace(sid, outcome_of):
    committed = SCENARIOS[sid].trace_path.read_text(encoding="utf-8")  # a checkout may use CRLF
    assert gt.dumps(outcome_of(sid).trace) == committed


def test_every_truth_table_cell_is_what_its_runs_do(outcome_of):
    definition = json.loads((PLUGIN_ROOT / "conversion_definition.json").read_text(encoding="utf-8"))
    axes = definition["truth_table_axes"]
    cells = set()
    for scenario in definition["scenarios"]:
        results = outcome_of(scenario["id"]).results
        target, enrichment = scenario["axes"]["target"], scenario["axes"]["github_enrichment"]
        # S5 also grades web addresses on the side; the cell is judged on the runs of its own target kind.
        own = [results[run["label"]] for run in SCENARIOS[scenario["id"]].runs
               if ("://" in run["target"] or run["target"] == "example/app") == (target == "remote_url")]
        reports = [r.output for r in own if "report" in r.output]
        assert reports, scenario["id"]
        if enrichment == "on":
            assert any(o["report"]["network_enabled"] for o in reports), scenario["id"]
        else:
            unasked = [o for o in reports if not any(a.startswith("--allow-network") for a in o["argv"])]
            assert unasked and not any(o["report"]["network_enabled"] for o in unasked), scenario["id"]
        cells.add((target, enrichment))
    assert cells == set(itertools.product(axes["target"], axes["github_enrichment"]))


@pytest.mark.parametrize("label", ["json", "dot", "terminal", "not-a-repo"])
def test_the_prescribed_command_itself_answers_like_the_replay(label, outcome_of):
    """The replay goes through the launcher's seam; offline, ``grade.py`` as written must say the same."""
    outcome = outcome_of("S1")
    replayed = outcome.results[label]
    done = subprocess.run(
        [sys.executable, str(PLUGIN_ROOT / "scripts" / "tools" / "grade.py"), *replayed.output["argv"]],
        cwd=replayed.output["cwd"],
        env=outcome.env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=180)
    assert done.returncode == replayed.exit_code
    assert done.stderr.strip() == replayed.output["stderr"]
    if "report" in replayed.output:
        assert json.loads(done.stdout) == replayed.output["report"]
    else:
        assert done.stdout == replayed.output["stdout"]


def test_a_real_gh_call_is_logged_even_when_the_command_swallows_the_refusal(tmp_path):
    log = tmp_path / "calls.jsonl"
    with pytest.raises(AssertionError):
        launcher._guard({"log": str(log)})(["gh", "auth", "status"])
    assert json.loads(log.read_text(encoding="utf-8")) == {"argv": ["gh", "auth", "status"],
                                                           "exit": launcher.UNSEAMED}
