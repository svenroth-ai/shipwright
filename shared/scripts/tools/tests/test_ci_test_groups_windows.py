"""windows-tests.yml as a matrix from `suite.ci_groups.windows` (iterate-2026-11-30-shared-tests-duration).

FR-01.17/AC08: the tests run on the code host spread over jobs that run side by side, and a test folder in no job, or
in two, fails the check. The Windows job ran the shared roots as ONE 33-38 min job; it now fans out over legs from the
same map ci.yml's matrix comes from.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.ci_test_groups_windows as win  # noqa: E402
from scripts.lib import ci_groups as cg  # noqa: E402
from scripts.lib import ci_groups_windows as cw  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parents[4]
_WORKFLOW = _REPO_ROOT / ".github" / "workflows" / "windows-tests.yml"
_SHARED_ROOTS = ["shared/scripts/tests", "shared/scripts/tools/tests", "shared/tests"]


def _block(**groups) -> dict:
    return {"groups": groups}


@pytest.mark.covers("FR-01.17/AC08")
def test_every_shared_root_is_in_exactly_one_windows_leg_of_this_repo():
    groups = cw.load(_REPO_ROOT)
    roots = win.runner.discover(_REPO_ROOT)
    assert cw.check_roots(groups, roots) == []
    assert sorted(r for g in groups for r in g.roots) == sorted(r for r in roots if r.startswith("shared/"))


@pytest.mark.covers("FR-01.17/AC08")
def test_check_roots_reports_a_missing_a_doubled_and_a_foreign_root():
    groups = cw.parse(_block(a={"roots": ["shared/tests", "plugins/p/tests"]}, b={"roots": ["shared/tests"]}))
    problems = "\n".join(cw.check_roots(groups, [*_SHARED_ROOTS, "plugins/p/tests"]))
    assert "shared/scripts/tests is in no Windows group" in problems
    assert "shared/tests is in two Windows groups" in problems
    assert "names plugins/p/tests" in problems, "a root outside shared/ is not the Windows job's"


@pytest.mark.parametrize("raw, needle", [
    ({"groups": {"g": {"roots": ["shared/tests"], "tasks": ["slow-lane"]}}}, "roots only"),
    ({"groups": {"g": {"roots": ["shared/tests"], "scanners": True}}}, "roots only"),
    ({"groups": {"g": {"roots": ["shared/tests"], "args": ["-n", "8"]}}}, "not configurable"),
    ({"groups": {"g": {"roots": ["shared/tests", "shared/scripts/tests"], "shards": 2}}}, "exactly one root"),
    ({"groups": {}}, "non-empty"),
    ({"groups": {"g": {"roots": ["shared/tests"]}}, "extra": 1}, "unknown key"),
    ([], "JSON object"),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_the_windows_block_is_parsed_strictly(raw, needle):
    with pytest.raises(cg.CiGroupsError, match=re.escape(needle)):
        cw.parse(raw)


@pytest.mark.covers("FR-01.17/AC08")
def test_the_ci_yml_map_still_parses_with_the_windows_block_beside_it():
    cfg = cg.load(_REPO_ROOT)
    assert "shared/tests" in cfg.root_to_group(), "the Linux map is untouched by the Windows block"


@pytest.mark.covers("FR-01.17/AC08")
def test_the_windows_matrix_fans_out_the_shards_into_parallel_legs(capsys):
    assert win.main(["--project-root", str(_REPO_ROOT), "matrix"]) == 0
    legs = json.loads(capsys.readouterr().out)["include"]
    titles = [leg["title"] for leg in legs]
    assert len(titles) == len(set(titles)) and len(legs) >= 3, "more than one leg, each named once"
    home = next(g for g in cw.load(_REPO_ROOT) if "shared/tests" in g.roots)
    assert len([leg for leg in legs if leg["group"] == home.id]) == home.shards > 1, \
        "shared/tests, the long root, is split into file shards"


@pytest.mark.covers("FR-01.17/AC08")
def test_the_matrix_command_refuses_an_unmapped_shared_root(tmp_path, monkeypatch, capsys):
    (tmp_path / "shipwright_test_config.json").write_text(json.dumps(
        {"suite": {"ci_groups": {"groups": {"g": {"roots": ["a/tests"]}},
                                 "windows": _block(w={"roots": ["shared/tests"]})}}}), encoding="utf-8")
    monkeypatch.setattr(win.runner, "discover", lambda root: ["a/tests", "shared/tests", "shared/new/tests"])
    assert win.main(["--project-root", str(tmp_path), "matrix"]) == 2
    assert "shared/new/tests is in no Windows group" in capsys.readouterr().err


@pytest.mark.parametrize("rel_root, workers", [("shared/tests", "4"), ("shared/scripts/tools/tests", None)])
@pytest.mark.covers("FR-01.17/AC08")
def test_a_leg_runs_the_roots_normal_selection_with_its_old_workers(rel_root, workers):
    """The argv the old hand-written loop used: -m 'not slow and not cross_plugin', -n 4 only for shared/tests (its
    suite.xdist entry capped at the runner's 4 cores), and the coverage tooling provisioned for every root."""
    argv, cwd = win.build_pytest(_REPO_ROOT, rel_root, [])
    assert cwd == _REPO_ROOT and argv[argv.index("pytest", 6) + 1] == rel_root
    assert argv[argv.index("-m") + 1] == "not slow and not cross_plugin"
    assert ("-n" in argv) == bool(workers) and (not workers or argv[argv.index("-n") + 1] == workers)
    assert ("pytest-xdist" in argv) == bool(workers)
    for pkg in ("pytest-cov", "coverage", "diff-cover==10.3.0", "pytest-mock"):
        assert pkg in argv
    assert not any(a.startswith(("--cov", "--junit")) for a in argv), "no coverage or JUnit hand-off on Windows"


@pytest.mark.covers("FR-01.17/AC08")
def test_a_shards_files_reach_pytest_through_a_file_never_the_command_line():
    """~400 paths of a shard would near Windows' 32k command-line limit; pytest (>= 8.2) reads them from @file."""
    files = ["shared/tests/test_events_fold_batch.py", "shared/tests/test_golden_trace.py"]
    argv, cwd = win.build_pytest(_REPO_ROOT, "shared/tests", files)
    at = [a for a in argv if a.startswith("@")]
    assert len(at) == 1 and not set(files) & set(argv) and "pytest>=8.2" in argv
    args_file = Path(at[0][1:])
    try:
        assert args_file.read_text(encoding="utf-8").split() == files and args_file.parent.name == win.RECORD_DIR
    finally:
        args_file.unlink()


@pytest.mark.covers("FR-01.17/AC08")
def test_a_shard_record_that_is_not_one_is_a_named_problem(tmp_path):
    (tmp_path / "a.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"root": "shared/tests", "shard": 1}), encoding="utf-8")
    records, problems = win.read_records(tmp_path)
    assert records == [] and [p.split(":")[0] for p in problems] == ["a.json", "b.json"]


@pytest.mark.covers("FR-01.17/AC08")
def test_the_workers_never_exceed_the_runners_cores(tmp_path):
    (tmp_path / "shipwright_test_config.json").write_text(json.dumps(
        {"suite": {"xdist": {"a/tests": 16, "b/tests": 2, "c/tests": 1, "d/tests": True}}}), encoding="utf-8")
    assert [cw.workers(tmp_path, r) for r in ("a/tests", "b/tests", "c/tests", "d/tests", "e/tests")] == \
        [cw.RUNNER_CORES, 2, None, None, None]


@pytest.mark.covers("FR-01.17/AC08")
def test_the_shards_of_a_leg_cover_the_root_exactly_once_and_the_aggregator_proves_it(monkeypatch, tmp_path):
    """Each leg partitions on its own runner, so the aggregator re-proves the cover from the legs' records."""
    counts = {f"shared/tests/test_{i}.py": i % 5 + 1 for i in range(20)}
    monkeypatch.setattr(win.runner, "_collect", lambda *a: counts)
    monkeypatch.setattr(win, "build_pytest", lambda root, rel, targets: (["pytest", *targets], root))
    ran = []
    monkeypatch.setattr(win.runner, "_exec", lambda cmd, cwd, env_extra=None: ran.append(cmd[1:]) or 0)
    sharded = next(g for g in cw.load(_REPO_ROOT) if g.shards > 1)
    leg = ["--project-root", str(_REPO_ROOT), "run", "--group", sharded.id, "--records", str(tmp_path), "--shard"]
    for k in range(1, sharded.shards + 1):
        assert win.main([*leg, str(k)]) == 0
    assert sorted(f for files in ran for f in files) == sorted(counts) and all(ran)
    assert win.main([*leg, str(sharded.shards + 1)]) == 2
    check = ["--project-root", str(_REPO_ROOT), "check-shards", "--dir", str(tmp_path)]
    assert win.main(check) == 0
    records = {f: json.loads(f.read_text(encoding="utf-8")) for f in tmp_path.glob("*.json")}
    assert len(records) == sharded.shards
    first, second = sorted(records)[:2]
    for broken in ({**records[first], "files": records[first]["files"][1:]},  # a file no shard ran
                   {**records[first], "files": records[first]["files"] + records[second]["files"][:1]},  # twice
                   {**records[first], "digest": "other"}):  # this runner collected something else
        first.write_text(json.dumps(broken), encoding="utf-8")
        assert win.main(check) == 1
    first.unlink()  # a leg that left no record
    assert win.main(check) == 1


@pytest.mark.covers("FR-01.17/AC08")
def test_only_shared_tests_runs_with_workers_on_windows():
    """Pinned: a root joining suite.xdist for F0's sake would otherwise start running in parallel on Windows unseen."""
    assert {r: cw.workers(_REPO_ROOT, r) for r in _SHARED_ROOTS if cw.workers(_REPO_ROOT, r)} == {"shared/tests": 4}


@pytest.mark.covers("FR-01.17/AC08")
def test_a_red_root_makes_its_leg_red(monkeypatch):
    monkeypatch.setattr(win, "build_pytest", lambda root, rel, targets: (["pytest"], root))
    monkeypatch.setattr(win.runner, "_exec", lambda cmd, cwd, env_extra=None: 1)
    single = next(g for g in cw.load(_REPO_ROOT) if g.shards == 1)
    assert win.main(["--project-root", str(_REPO_ROOT), "run", "--group", single.id]) == 1


@pytest.mark.covers("FR-01.17/AC08")
def test_the_workflow_takes_its_legs_from_the_map_and_keeps_one_verdict():
    """No hand-written root loop: the legs come from the planner, every leg runs the leg runner, and the old check
    name survives as a fail-closed aggregator. ci.yml never runs a Windows leg (it stays serial)."""
    text = _WORKFLOW.read_text(encoding="utf-8")
    assert "ci_test_groups_windows.py matrix" in text and "ci_test_groups_windows.py run" in text
    assert "for dir in" not in text and "fromJSON(needs.windows-plan.outputs.matrix)" in text
    assert "name: Shared tests (Windows)\n" in text and "all(.[]; .result == \"success\")" in text
    assert "ci_test_groups_windows.py check-shards" in text, "the aggregator proves the shards' exact cover"
    assert "runs-on: windows-latest" in text and "fail-fast: false" in text
    assert "ci_test_groups_windows" not in (_REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
