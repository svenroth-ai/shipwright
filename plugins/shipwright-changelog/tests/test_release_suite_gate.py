"""``release.py prepare`` is a gate on the key-scenario release suite of Shipwright's own repository (intent pyramid U8c, FR-01.10/AC25).

L1 with the injected runner (no process): when the gate applies, what it asks, what stops the release (and names the scenario), what
a skip records, and that a project without the suite is not touched at all.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib import release_runstate, release_suite_gate

from .test_release_cli import ok_runner, run_prepare

pytestmark = pytest.mark.covers("FR-01.10/AC25")

GREEN = {"suite_version": 1, "status": "passed", "minutes": 2.5, "failed": [], "detail": "9 scenario(s) green in 2.5 min of 30",
         "scenarios": [{"scenario": "SCN-03", "status": "passed", "minutes": 0.5}]}


def _suite(answer: dict | None = None, **result) -> dict:
    return {"release-suite": {"stdout": json.dumps(answer if answer is not None else GREEN), **result}}


def _with_suite(root: Path, budget: float | None = None) -> Path:
    config = root / "shared" / "config" / "scenario_selection.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"release_suite": {"budget_minutes": budget}} if budget else {}), encoding="utf-8")
    return root


def test_a_project_without_the_suite_runs_no_command_and_reports_none(tmp_path, plugin_root):
    fake = ok_runner()
    code, out = run_prepare(tmp_path, plugin_root, fake)
    assert code == 0 and out["release_suite"] is None and "release-suite" not in fake.keys()
    assert not [n for n in out["notices"] if "release suite" in n]


def test_prepare_asks_the_suite_before_anything_is_written_with_the_budget_plus_margin_as_timeout(tmp_path, plugin_root):
    fake = ok_runner(**_suite())
    code, out = run_prepare(_with_suite(tmp_path, 20), plugin_root, fake)
    assert code == 0 and out["status"] == "ok" and out["release_suite"]["status"] == "passed"
    argv = fake.argv("release-suite")
    assert argv[:2] == ["uv", "run"] and argv[2].replace("\\", "/").endswith("shared/scripts/tools/run_release_suite.py")
    assert argv[3:] == ["--project-root", str(tmp_path), "--json"]
    assert fake.opts["release-suite"] == {"timeout": (20 + release_suite_gate.MARGIN_MINUTES) * 60}
    assert fake.keys().index("release-suite") > fake.keys().index("tag-check")
    assert any(n.startswith("Notice: key-scenario release suite: 9 scenario(s) green") for n in out["notices"])
    assert json.loads(release_runstate.state_path(tmp_path).read_text(encoding="utf-8"))["release_suite"]["status"] == "passed"


@pytest.mark.parametrize("answer, exit_code, why", [
    ({**GREEN, "status": "failed", "failed": ["SCN-03", "SCN-09"], "detail": "release suite red: SCN-03 (failed), SCN-09 (timeout)"}, 1, "red"),
    ({**GREEN, "status": "inconsistent", "detail": "the scenario bindings, the intent and the config disagree: SCN-05 has no bound test"}, 1, "bindings"),
    ({**GREEN, "suite_version": 2}, 0, "another shape"),
    ({**GREEN, "suite_version": True}, 0, "true is not the integer 1"),
    ({**GREEN, "status": "green"}, 0, "a status the tool never says"),
    ({**GREEN, "failed": "SCN-03"}, 0, "failed is not a list"),
])
def test_a_red_inconsistent_or_unusable_answer_stops_the_release_and_writes_nothing(tmp_path, plugin_root, answer, exit_code, why):
    fake = ok_runner(**_suite(answer, exit=exit_code))
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, fake)
    assert code == 1 and out["status"] == "stop" and out["reason"] == "release_suite_red", why
    assert "Release stopped" in out["message"] and "--skip-release-suite" in out["message"]
    assert not release_runstate.state_path(tmp_path).exists()  # nothing written, nothing consumed
    assert "parse-commits" in fake.keys() and "aggregate" not in fake.keys()


def test_the_stop_names_every_scenario_that_is_not_green(tmp_path, plugin_root):
    red = {**GREEN, "status": "failed", "failed": ["SCN-03", "SCN-09"], "detail": "release suite red: SCN-03 (failed), SCN-09 (timeout)"}
    _, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**_suite(red, exit=1)))
    assert "SCN-03 (failed), SCN-09 (timeout)" in out["message"] and "Scenarios: SCN-03, SCN-09." in out["message"]
    assert out["release_suite"]["failed"] == ["SCN-03", "SCN-09"]


def test_a_tool_that_could_not_run_is_red_not_green_and_shows_what_it_said(tmp_path, plugin_root):
    fake = ok_runner(**{"release-suite": {"exit": 2, "stdout": "", "stderr": "run_release_suite: cannot read the config"}})
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, fake)
    assert code == 1 and out["release_suite"]["status"] == "unavailable"
    assert "no usable answer (exit 2)" in out["message"] and "cannot read the config" in out["message"]


def test_a_green_answer_with_a_failing_exit_code_is_no_green(tmp_path, plugin_root):
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**_suite(exit=1)))
    assert code == 1 and out["release_suite"]["status"] == "unavailable"


def test_a_skip_with_a_reason_runs_nothing_goes_on_and_is_recorded(tmp_path, plugin_root):
    fake = ok_runner()
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, fake, skip_release_suite="CI host is down, fix released by hand")
    assert code == 0 and out["status"] == "ok" and "release-suite" not in fake.keys()
    assert out["release_suite"]["status"] == "skipped" and out["release_suite"]["reason"].startswith("CI host is down")
    assert any("was skipped: CI host is down" in n for n in out["notices"])
    stored = json.loads(release_runstate.state_path(tmp_path).read_text(encoding="utf-8"))["release_suite"]
    assert stored["status"] == "skipped" and stored["reason"].startswith("CI host is down")


def test_a_skip_in_a_project_without_the_suite_is_ignored(tmp_path, plugin_root):
    _, out = run_prepare(tmp_path, plugin_root, ok_runner(), skip_release_suite="not needed")
    assert out["release_suite"] is None


def test_the_budget_falls_back_to_thirty_minutes_when_the_config_has_none(tmp_path):
    assert release_suite_gate._budget(_with_suite(tmp_path)) == 30.0


def test_a_suite_that_says_not_applicable_where_the_gate_applies_is_no_green(tmp_path, plugin_root):
    answer = {"suite_version": 1, "status": "not_applicable", "minutes": 0.0, "failed": [], "detail": "no config here", "scenarios": []}
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**_suite(answer)))
    assert code == 1 and out["reason"] == "release_suite_red" and out["release_suite"]["status"] == "unavailable"


def test_the_tree_that_was_tested_is_recorded(tmp_path, plugin_root):
    answer = dict(GREEN, head="a" * 40, dirty=True)
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**_suite(answer)))
    assert code == 0 and out["release_suite"]["head"] == "a" * 40 and out["release_suite"]["dirty"] is True


def test_scenarios_without_a_release_test_are_named_in_a_notice(tmp_path, plugin_root):
    answer = dict(GREEN, unbound={"SCN-14": "overnight", "SCN-11": "codex"})
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**_suite(answer)))
    assert code == 0 and out["release_suite"]["unbound"] == ["SCN-11", "SCN-14"]
    assert any("without a release test: SCN-11, SCN-14" in n for n in out["notices"])


def test_the_suite_version_and_config_path_of_the_tool_and_the_gate_agree():
    import re
    tool = (Path(__file__).resolve().parents[3] / "shared" / "scripts" / "tools" / "run_release_suite.py").read_text(encoding="utf-8")
    assert f"SUITE_VERSION = {release_suite_gate.SUITE_VERSION}" in tool  # read as text: a plugin never imports the shared tool
    assert re.search(rf'CONFIG_REL = "{re.escape(release_suite_gate.CONFIG_REL)}"', tool)

@pytest.mark.parametrize("bad", [{"scenarios": []}, {"scenarios": [{"scenario": "SCN-03", "status": "failed"}]}, {"failed": ["SCN-03"]}, {"scenarios": None}])
def test_a_green_answer_that_shows_no_green_scenario_or_contradicts_itself_is_no_green(tmp_path, plugin_root, bad):
    code, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**_suite(dict(GREEN, **bad))))
    assert code == 1 and out["release_suite"]["status"] == "unavailable"


def test_an_override_that_meets_a_release_started_during_the_suite_records_it_and_does_not_reuse_its_state(tmp_path, plugin_root):
    """The suite runs for minutes: a driven release of the same version may write its run state meanwhile. The second look must keep
    the take-over record (it was thrown away once), so the override is recorded and the other release's run id is not reused."""
    from .test_release_concurrent import PR, STATE

    def suite_answer(_argv):  # the other release starts while the suite runs
        release_runstate.save(tmp_path, {**STATE, "waiting_for_merge": True, "pr_url": PR, "on_trunk": False})
        return {"stdout": json.dumps(GREEN)}

    code, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**{"release-suite": suite_answer}), take_over=True)
    state = release_runstate.stored(tmp_path, out["version"])
    assert code == 0 and state["run_id"] != "run-auto" and state["took_over"]["run_id"] == "run-auto"
    assert not state.get("waiting_for_merge") and any("--take-over-release" in n for n in out["notices"])


def test_without_the_override_a_release_started_during_the_suite_is_refused(tmp_path, plugin_root):
    from .test_release_concurrent import PR, STATE

    def suite_answer(_argv):
        release_runstate.save(tmp_path, {**STATE, "waiting_for_merge": True, "pr_url": PR, "on_trunk": False})
        return {"stdout": json.dumps(GREEN)}

    code, out = run_prepare(_with_suite(tmp_path), plugin_root, ok_runner(**{"release-suite": suite_answer}))
    assert code == 1 and out["reason"] == "automatic_release_in_progress"



@pytest.mark.parametrize(("config", "expected"), [('{"release_suite": {"budget_minutes": 12}}', 12.0), ('{"release_suite": {"budget_minutes": NaN}}', 30.0),
                                                  ('{"release_suite": {"budget_minutes": -5}}', 30.0), ('{"release_suite": {"budget_minutes": 1e6}}', 30.0),
                                                  ('{"release_suite": {"budget_minutes": "x"}}', 30.0), ("not json", 30.0), ("{}", 30.0)])
def test_the_gate_reads_a_usable_budget_and_falls_back_to_thirty_for_any_other(tmp_path, config, expected):
    path = tmp_path / "shared" / "config" / "scenario_selection.json"
    path.parent.mkdir(parents=True)
    path.write_text(config, encoding="utf-8")
    assert release_suite_gate._budget(tmp_path) == expected
