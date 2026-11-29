"""CI test groups: one map (`suite.ci_groups`) -> a parallel matrix that runs EVERY test.

iterate-2026-11-29-ci-parallel-groups. FR-01.17/AC08: every test the project has runs on the
code host, the slow ones included, spread over jobs that run side by side; a test folder in no
job, or in two, fails the check instead of being silently left out or run twice.
"""

from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.ci_test_groups as runner  # noqa: E402
from scripts.lib import ci_groups as cg  # noqa: E402

gatherer = runner.gatherer
_REPO_ROOT = Path(__file__).resolve().parents[4]


def _cfg(**groups) -> dict:
    return {"groups": groups or {"g": {"roots": ["a/tests"]}}}


# ---------------------------------------------------------------- the guard on THIS repo

@pytest.mark.covers("FR-01.17/AC08")
def test_every_discovered_test_root_is_in_exactly_one_group():
    """The guard the operator asked for: a root in no group, or in two, fails here (and the
    matrix step refuses to plan, so CI fails too)."""
    cfg = cg.load(_REPO_ROOT)
    assert cg.check_roots(cfg, runner.discover(_REPO_ROOT)) == []


@pytest.mark.covers("FR-01.17/AC08")
def test_check_roots_reports_both_directions():
    cfg = cg.parse(_cfg(x={"roots": ["a/tests", "b/tests"]}, y={"roots": ["b/tests", "gone/tests"]}))
    problems = "\n".join(cg.check_roots(cfg, ["a/tests", "b/tests", "new/tests"]))
    assert "new/tests" in problems, "a root in no group"
    assert "b/tests" in problems, "a root in two groups"
    assert "gone/tests" in problems, "a map entry for a root that does not exist"


@pytest.mark.covers("FR-01.17/AC08")
def test_the_matrix_command_refuses_an_unmapped_root(tmp_path, monkeypatch, capsys):
    (tmp_path / "shipwright_test_config.json").write_text(
        json.dumps({"suite": {"ci_groups": _cfg()}}), encoding="utf-8")
    monkeypatch.setattr(runner, "discover", lambda root: ["a/tests", "b/tests"])
    assert runner.main(["--project-root", str(tmp_path), "matrix"]) == 2
    assert "b/tests" in capsys.readouterr().err


@pytest.mark.parametrize("raw, needle", [
    ({"groups": {"g": {"roots": ["a/tests"], "args": ["-n", "4"]}}}, "not configurable"),
    ({"groups": {"g": {"roots": ["a/tests", "b/tests"], "shards": 2}}}, "exactly one root"),
    ({"groups": {"g": {}}}, "runs nothing"),
    ({"groups": {"g": {"roots": ["a/tests"]}}, "known_broken": {"a/tests/t.py::x": "flaky"}}, "trg-"),
    ({"groups": {"g": {"roots": ["a/tests"]}}, "slow_lane": {"a/tests": "slow"}}, "slow-lane"),
    ({"groups": {"g": {"roots": ["a/tests"]}}, "extra": 1}, "unknown key"),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_the_map_is_parsed_strictly(raw, needle):
    with pytest.raises(cg.CiGroupsError, match=re.escape(needle)):
        cg.parse(raw)


@pytest.mark.covers("FR-01.17/AC08")
def test_the_matrix_fans_out_shards_and_marks_the_scanner_leg():
    cfg = cg.load(_REPO_ROOT)
    legs = cg.matrix(cfg)
    titles = [leg["title"] for leg in legs]
    assert len(titles) == len(set(titles)), "artifact names derive from group+shard: must be unique"
    assert len(legs) == 8, "AC3: eight legs, balanced by measured duration"
    scanner = [leg for leg in legs if leg["scanners"]]
    assert [leg["group"] for leg in scanner] == ["replay-and-scanners"]
    group = cfg.group("replay-and-scanners")
    assert "plugins/shipwright-security/tests" in group.roots and "events-replay-gate" in group.tasks
    assert sum("events-replay-gate" in g.tasks for g in cfg.groups) == 1, "the replay gate has ONE home"


# ---------------------------------------------------------------- slow lane

def _gating_marker(rel_root: str) -> str:
    marker = runner.plan_root(_REPO_ROOT, _REPO_ROOT / rel_root, _REPO_ROOT, 0).marker_expr
    if marker:
        return marker
    addopts = re.search(r'addopts = "(.*)"', (_REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return re.search(r"-m '([^']+)'", addopts.group(1)).group(1)


@pytest.mark.covers("FR-01.17/AC08")
def test_each_slow_lane_is_the_exact_complement_of_its_roots_normal_run():
    """Across every combination of the two markers, a test runs in exactly ONE of the two lanes:
    never twice, never in neither."""
    cfg = cg.load(_REPO_ROOT)
    assert cfg.slow_lane, "the shared slow/cross_plugin and integration slow tests must run in CI"
    for rel_root, lane in cfg.slow_lane.items():
        gating = _gating_marker(rel_root)
        for slow, cross in itertools.product((False, True), repeat=2):
            env = {"slow": slow, "cross_plugin": cross}
            in_gating, in_lane = eval(gating, {}, env), eval(lane, {}, env)  # noqa: S307 - our own marker text
            assert in_gating != in_lane, (rel_root, env, gating, lane)


@pytest.mark.covers("FR-01.17/AC08")
def test_every_root_that_deselects_tests_has_a_lane_or_a_reason():
    """Derived, not trusted: a root whose normal run deselects tests (an explicit -m or one in its
    own addopts) must hand them to a slow lane or name where they run - dropping a lane entry
    makes planning fail instead of silently running those tests nowhere."""
    cfg = cg.load(_REPO_ROOT)
    roots = runner.discover(_REPO_ROOT)
    gating = {r: runner.gating_marker(_REPO_ROOT, r) for r in roots}
    assert gating["plugins/shipwright-grade/tests"] == "not empirical", "read from the plugin's own addopts"
    assert gating["integration-tests"] == "not slow", "read from the repo-root addopts"
    assert cg.check_roots(cfg, roots, gating) == []
    dropped = cg.CiGroups(cfg.groups, {k: v for k, v in cfg.slow_lane.items() if k != "shared/scripts/tests"},
                          cfg.known_broken, cfg.lane_exempt)
    assert any("shared/scripts/tests" in p and "run nowhere" in p for p in cg.check_roots(dropped, roots, gating))


@pytest.mark.covers("FR-01.17/AC08")
def test_known_broken_names_real_tests_in_a_slow_lane_with_a_triage_card():
    cfg = cg.load(_REPO_ROOT)
    roots = runner.discover(_REPO_ROOT)
    for node, reason in cfg.known_broken.items():
        path, _, name = node.partition("::")
        assert (_REPO_ROOT / path).is_file(), node
        assert re.search(rf"def {re.escape(name.split('[')[0].split('::')[-1])}\(",
                         (_REPO_ROOT / path).read_text(encoding="utf-8")), node
        assert cg.root_of_node(node, roots) in cfg.slow_lane, f"{node}: only slow-lane tests may be listed"
        assert cg.TRIAGE_ID.search(reason), node


def _fake_exec(calls):
    def fake(cmd, cwd, env_extra=None):
        calls.append((list(cmd), Path(cwd), env_extra))
        return 0
    return fake


@pytest.mark.covers("FR-01.17/AC08")
def test_known_broken_deselects_only_in_the_slow_lane_never_in_a_normal_run(tmp_path, monkeypatch):
    cfg = cg.load(_REPO_ROOT)
    calls = []
    monkeypatch.setattr(runner, "_exec", _fake_exec(calls))
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps([{"rel_root": "shared/tests", "junit_out": str(tmp_path / "s.xml")}]))
    monkeypatch.setattr(runner, "_collect", lambda *a: {"shared/tests/test_a.py": 3, "shared/tests/test_b.py": 2,
                                                         "shared/tests/test_c.py": 1})
    group = cg.Group("shared-tests", ("shared/tests",), shards=3)
    (tmp_path / "shared" / "tests").mkdir(parents=True)  # a shared root measures shared/
    built = []
    real_build = runner.build_pytest

    def spy(project_root, rel_root, targets, **kw):
        built.append((targets, kw))
        return ["pytest"], tmp_path

    monkeypatch.setattr(runner, "build_pytest", spy)
    for k in (1, 2, 3):
        assert runner.run_root(tmp_path, group, "shared/tests", k, plan, tmp_path) == 0
        assert cg.shard_record(tmp_path, "shared/tests", k, 3).is_file()
    assert sorted(t for targets, _ in built for t in targets) == [
        "shared/tests/test_a.py", "shared/tests/test_b.py", "shared/tests/test_c.py"]
    assert all(not kw.get("deselect") for _, kw in built), "a normal run never deselects known_broken"
    assert all(cg.SHARD_DIR in Path(kw["junit"]).as_posix() for _, kw in built)
    assert [Path(kw["cov_file"]).name for _, kw in built] == [
        f".coverage.shared-tests.shard-{k}-of-3" for k in (1, 2, 3)]
    monkeypatch.setattr(runner, "build_pytest", real_build)
    calls.clear()
    broken = [n for n in cfg.known_broken if n.startswith("shared/tests/")]
    listed = "\n".join(f"{n}" for n in broken)
    monkeypatch.setattr(runner, "_collect_text", lambda *a: listed)
    rc, reports = runner.run_slow_lane(_REPO_ROOT, cg.CiGroups(cfg.groups, {"shared/tests": "slow or cross_plugin"},
                                                               cfg.known_broken), runner.discover(_REPO_ROOT))
    (cmd, cwd, env), = calls
    assert rc == 0 and reports == ["/".join((cg.LANE_DIR, "slow-shared-tests.xml"))]
    assert cmd.count("--deselect") == len(broken) and "--cov" not in " ".join(cmd)
    assert cmd[cmd.index("-m") + 1] == "slow or cross_plugin"


@pytest.mark.covers("FR-01.17/AC08")
def test_the_slow_lane_refuses_a_known_broken_id_it_did_not_collect(monkeypatch):
    cfg = cg.load(_REPO_ROOT)
    monkeypatch.setattr(runner, "_collect_text", lambda *a: "")
    monkeypatch.setattr(runner, "_exec", _fake_exec([]))
    lane = cg.CiGroups(cfg.groups, {"shared/tests": "slow or cross_plugin"}, cfg.known_broken)
    with pytest.raises(cg.CiGroupsError, match="not in the slow lane"):
        runner.run_slow_lane(_REPO_ROOT, lane, runner.discover(_REPO_ROOT))


@pytest.mark.covers("FR-01.17/AC08")
def test_a_known_broken_entry_may_not_sweep_a_longer_test_name(monkeypatch):
    """pytest --deselect matches by prefix: `test_x` would also drop `test_x_extra` - refused."""
    cfg = cg.load(_REPO_ROOT)
    broken = [n for n in cfg.known_broken if n.startswith("integration-tests/")][:1]
    listed = "\n".join([broken[0], broken[0] + "_extra", broken[0] + "[param]"])
    monkeypatch.setattr(runner, "_collect_text", lambda *a: listed)
    monkeypatch.setattr(runner, "_exec", _fake_exec([]))
    lane = cg.CiGroups(cfg.groups, {"integration-tests": "slow"}, {broken[0]: cfg.known_broken[broken[0]]})
    with pytest.raises(cg.CiGroupsError, match=re.escape(broken[0] + "_extra")):
        runner.run_slow_lane(_REPO_ROOT, lane, runner.discover(_REPO_ROOT))
    # parametrized variants of the SAME test are what the entry means to deselect: allowed
    monkeypatch.setattr(runner, "_collect_text", lambda *a: "\n".join([broken[0], broken[0] + "[param]"]))
    assert runner.run_slow_lane(_REPO_ROOT, lane, runner.discover(_REPO_ROOT))[0] == 0


@pytest.mark.covers("FR-01.17/AC08")
def test_slow_lane_reports_stay_outside_the_junit_plan():
    """The manifest stages plan entries only; a lane report must never pose as a root's evidence."""
    assert cg.LANE_DIR.startswith(".ci-junit/") and cg.LANE_DIR not in (cg.SHARD_DIR, cg.LEG_DIR)
    for rel_root in runner.discover(_REPO_ROOT):
        out = runner.plan_root(_REPO_ROOT, _REPO_ROOT / rel_root, _REPO_ROOT / ".ci-junit" / "raw", 0).junit_out
        assert cg.LANE_DIR not in Path(out).as_posix()


# ---------------------------------------------------------------- argv parity with the old loops

_TABLE = [
    # rel_root, cwd (repo-relative), -m, --cov=, extra --with
    ("plugins/shipwright-iterate/tests", "plugins/shipwright-iterate", None, "scripts", None),
    ("shared/tests", ".", "not slow and not cross_plugin", "shared", "diff-cover==10.3.0"),
    ("shared/scripts/tools/tests", ".", "not slow and not cross_plugin", "shared", "diff-cover==10.3.0"),
    ("integration-tests", ".", None, "shared", None),
]


@pytest.mark.parametrize("rel_root, cwd, marker, cov, extra", _TABLE)
@pytest.mark.covers("FR-01.17/AC08")
def test_the_runner_builds_the_old_loops_argv(rel_root, cwd, marker, cov, extra):
    plan = runner.plan_root(_REPO_ROOT, _REPO_ROOT / rel_root, _REPO_ROOT, 0)
    argv, got_cwd = runner.build_pytest(_REPO_ROOT, rel_root, [], marker=plan.marker_expr, junit="j.xml",
                                        cov_file="/x/.coverage.l", extra=("-v",))
    assert got_cwd == (_REPO_ROOT / cwd).resolve() or got_cwd == _REPO_ROOT / cwd
    assert argv[:6] == ["uv", "run", "--with", "pytest", "--with", "pytest-mock"]
    assert "pytest-cov" in argv and (extra in argv) == bool(extra)
    assert ("-m" in argv) == bool(marker) and (not marker or argv[argv.index("-m") + 1] == marker)
    assert f"--cov={cov}" in argv and "--junit-xml=j.xml" in argv and "--cov-report=" in argv
    assert any(a.startswith("--cov-config=") and a.endswith("pyproject.toml") for a in argv)


@pytest.mark.parametrize("flag", ["-n", "-n4", "--numprocesses=2", "--dist=load", "-pxdist"])
@pytest.mark.covers("FR-01.17/AC08")
def test_ci_stays_serial_whatever_reaches_the_argv(flag):
    with pytest.raises(cg.CiGroupsError, match="serial"):
        runner.build_pytest(_REPO_ROOT, "shared/tests", [], marker=None, junit=None, cov_file=None, extra=(flag,))


@pytest.mark.covers("FR-01.17/AC08")
def test_a_collection_error_fails_instead_of_dropping_files(tmp_path, monkeypatch):
    """A real pytest run over a planted syntax-error file: the root must fail, not shard without it."""
    tests = tmp_path / "plugins" / "p" / "tests"
    tests.mkdir(parents=True)
    (tmp_path / "plugins" / "p" / "pyproject.toml").write_text("[tool.pytest.ini_options]\naddopts = \"-v\"\n")
    (tests / "test_ok.py").write_text("def test_ok():\n    pass\n")
    (tests / "test_bad.py").write_text("def test_bad(:\n")
    monkeypatch.setattr(runner, "UV", (sys.executable, "-m"))
    with pytest.raises(cg.CiGroupsError, match="collecting plugins/p/tests failed"):
        runner._collect(tmp_path, "plugins/p/tests", None)
    (tests / "test_bad.py").unlink()
    assert runner._collect(tmp_path, "plugins/p/tests", None) == {"tests/test_ok.py": 1}


@pytest.mark.covers("FR-01.17/AC08")
def test_real_collection_lists_node_ids_whatever_the_addopts_say():
    """The root pyproject's addopts carry -v; collection drops addopts so -q means node ids and
    -qq means per-file counts. Real pytest, the real integration-tests slow lane."""
    ids = {ln.strip() for ln in runner._collect_text(_REPO_ROOT, "integration-tests", "slow", "-q").splitlines()
           if "::" in ln}
    broken = [n for n in cg.load(_REPO_ROOT).known_broken if n.startswith("integration-tests/")]
    assert broken and set(broken) <= ids
    counts = runner._collect(_REPO_ROOT, "integration-tests", "slow")
    assert counts and all(path.endswith(".py") for path in counts)


# ---------------------------------------------------------------- sharding + gather

@pytest.mark.covers("FR-01.17/AC08")
def test_partition_is_an_exact_deterministic_cover():
    counts = {f"t/test_{i}.py": (i * 7) % 11 + 1 for i in range(40)}
    bins = cg.partition(counts, 3)
    assert sorted(f for b in bins for f in b) == sorted(counts)
    assert bins == cg.partition(dict(reversed(list(counts.items()))), 3)
    loads = [sum(counts[f] for f in b) for b in bins]
    assert max(loads) - min(loads) <= max(counts.values())
    with pytest.raises(cg.CiGroupsError):
        cg.partition({"t/a.py": 1}, 2)


@pytest.mark.covers("FR-01.17/AC08")
def test_collect_counts_parse_pytest_quiet_output():
    out = "shared/tests/test_a.py: 12\nshared\\tests\\test_b.py: 3\n\n15 tests collected\n"
    assert cg.parse_collect_counts(out) == {"shared/tests/test_a.py": 12, "shared/tests/test_b.py": 3}
