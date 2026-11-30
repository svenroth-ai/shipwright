"""CI test groups, guard side: the CI-gate guard counts mapped roots only when ci.yml runs the
groups, and combine_coverage folds the matrix's coverage labels correctly.

iterate-2026-11-29-ci-parallel-groups (FR-01.17/AC08).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.lib import ci_groups as cg  # noqa: E402



def _cfg() -> dict:
    return {"groups": {"g": {"roots": ["a/tests"]}}}


@pytest.mark.parametrize("label, plugin", [
    ("shipwright-x.shard-2-of-3", "shipwright-x"), ("shipwright-x", "shipwright-x"),
    ("shared-tests.shard-1-of-3", None), ("integration-tests", None), ("shared-scripts-tests", None),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_combine_remaps_plugin_shards_and_leaves_other_labels_repo_relative(tmp_path, label, plugin):
    import scripts.tools.combine_coverage as combine

    (tmp_path / "plugins" / "shipwright-x" / "scripts").mkdir(parents=True)
    assert combine.resolve_plugin_label(label, tmp_path) == plugin


@pytest.mark.parametrize("workflow, run, covered", [
    ("ci.yml", "uv run --with pytest shared/scripts/tools/ci_test_groups.py run --group g", True),
    ("ci.yml", "# uv run shared/scripts/tools/ci_test_groups.py run --group g\necho off", False),
    ("other.yml", "uv run shared/scripts/tools/ci_test_groups.py run --group g", False),
    ("ci.yml", "uv run shared/scripts/tools/ci_test_groups.py matrix", False),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_the_gate_guard_counts_mapped_roots_only_when_ci_yml_runs_the_groups(tmp_path, workflow, run, covered):
    import scripts.tools.check_ci_gate_coverage as guard
    from scripts.lib.ci_gate_scan import Step

    (tmp_path / "shipwright_test_config.json").write_text(
        json.dumps({"suite": {"ci_groups": _cfg()}}), encoding="utf-8")
    steps = [Step(workflow, "j", "Run", run, "", False)]
    roots = cg.mapped_roots_if_run(tmp_path, steps)
    assert roots == (["a/tests"] if covered else [])
    assert guard.check_test_dir_coverage(["a/tests/sub"], steps, roots) == ([] if covered else ["a/tests/sub"])


_LANE = {"groups": {"g": {"roots": ["a/tests"], "tasks": ["slow-lane"]}}, "slow_lane": {"a/tests": "slow"}}


@pytest.mark.parametrize("whole", [
    {"b/tests": ["b/tests/test_x.py"]},          # a root without a slow lane
    {"a/tests": ["b/tests/test_x.py"]},          # a file outside its root
    {"a/tests": []},                             # nothing to run whole
    {"a/tests": ["a/tests/conftest.txt"]},       # not a test module
])
@pytest.mark.covers("FR-01.17/AC08")
def test_lane_whole_files_is_parsed_strictly(whole):
    with pytest.raises(cg.CiGroupsError, match="lane_whole_files"):
        cg.parse({**_LANE, "lane_whole_files": whole})
    assert cg.parse({**_LANE, "lane_whole_files": {"a/tests": ["a/tests/test_x.py"]}}).lane_whole_files == {
        "a/tests": ("a/tests/test_x.py",)}


@pytest.mark.covers("FR-01.17/AC08")
def test_a_gate_spanning_markers_runs_whole_in_the_one_lane_session(monkeypatch):
    """The D2V gate fails a session that ran its slow METHOD 1 without its fast METHODs 2-4: the lane
    runs the gate files whole beside the marker-selected tests, under one -m that selects everything."""
    import scripts.tools.ci_test_groups as runner

    repo = Path(__file__).resolve().parents[4]
    cfg = cg.load(repo)
    whole = cfg.lane_whole_files["shared/tests"]
    assert all((repo / f).is_file() for f in whole) and any("d2v" in f for f in whole)
    broken = [n for n in cfg.known_broken if n.startswith("shared/tests/")]
    other = "shared/tests/test_list_iterate_branches.py::TestIntegration"
    gate_slow = f"{whole[0]}::test_concurrency_stress_200_trials"
    monkeypatch.setattr(runner, "_collect_text", lambda *a: "\n".join([*broken, other, gate_slow]))
    calls = []
    monkeypatch.setattr(runner, "_exec", lambda cmd, cwd, env_extra=None: calls.append(list(cmd)) or 0)
    lane = cg.CiGroups(cfg.groups, {"shared/tests": cfg.slow_lane["shared/tests"]}, cfg.known_broken,
                       {}, cfg.lane_whole_files)
    assert runner.run_slow_lane(repo, lane, runner.discover(repo))[0] == 0
    (cmd,) = calls
    assert cmd[cmd.index("-m") + 1] == "slow or not slow"
    assert all(f in cmd for f in whole) and other in cmd and gate_slow not in cmd  # the file covers it
    assert cmd.count("--deselect") == len(broken)


@pytest.mark.covers("FR-01.17/AC08")
def test_a_sharded_group_may_carry_only_a_pre_task():
    one = {"roots": ["a/tests"], "shards": 2}
    assert cg.parse({"groups": {"g": {**one, "tasks": ["warm-release-scenarios"]}}}).group("g").shards == 2
    with pytest.raises(cg.CiGroupsError, match="sharded group"):
        cg.parse({"groups": {"g": {**one, "tasks": ["events-replay-gate"]}}})
    with pytest.raises(cg.CiGroupsError, match="empty group"):  # a pre-task alone runs no test
        cg.parse({"groups": {"g": {"roots": [], "tasks": ["warm-release-scenarios"]}}})
    import scripts.tools.ci_test_groups as runner
    assert set(runner.PRE) == set(cg.PRE_TASKS), "every pre-task has its own command"


@pytest.mark.parametrize("warm_rc", [0, 1])
@pytest.mark.covers("FR-01.17/AC08")
def test_a_pre_task_runs_before_the_roots_and_its_failure_fails_the_leg(tmp_path, monkeypatch, warm_rc):
    import argparse

    import scripts.tools.ci_test_groups as runner

    group = cg.Group("cl", ("a/tests",), shards=2, tasks=("warm-release-scenarios",))
    cfg = cg.CiGroups((group,))
    monkeypatch.setattr(runner, "load_checked", lambda root: (cfg, ["a/tests"]))
    order = []
    monkeypatch.setattr(runner, "_exec", lambda cmd, cwd, env_extra=None: order.append(Path(cmd[-1]).name) or warm_rc)
    monkeypatch.setattr(runner, "run_root", lambda *a: order.append(a[2]) or 0)
    args = argparse.Namespace(project_root=tmp_path, group="cl", shard=2, plan=tmp_path / "p.json", cov_dir=tmp_path)
    assert runner.cmd_run(args) == warm_rc
    assert order == ["warm_release_scenarios.py", "a/tests"]
    sentinel = json.loads(cg.leg_sentinel(tmp_path, "cl", 2, 2).read_text(encoding="utf-8"))
    assert sentinel["failed"] == (["warm-release-scenarios"] if warm_rc else [])
