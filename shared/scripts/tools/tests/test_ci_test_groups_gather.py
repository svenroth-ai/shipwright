"""CI test groups, gather side: shard merging, leg sentinels, and the shrink-only test lanes.

iterate-2026-11-29-ci-parallel-groups (FR-01.17/AC08); the map/runner side lives in
test_ci_test_groups.py.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.ci_test_groups as runner  # noqa: E402
from scripts.lib import ci_groups as cg  # noqa: E402

gatherer = runner.gatherer


def _cfg(**groups) -> dict:
    return {"groups": groups or {"g": {"roots": ["a/tests"]}}}


def _shard(root: Path, k: int, n: int, files: list[str], all_: list[str], cases: list[str], digest="d"):
    out = str(root / "raw" / "00-r.xml")
    rec = cg.shard_record(root, "r/tests", k, n)
    rec.parent.mkdir(parents=True, exist_ok=True)
    rec.write_text(json.dumps({"root": "r/tests", "digest": digest, "all": all_, "files": files}))
    xml = "".join(f'<testcase classname="c" name="{c}"/>' for c in cases)
    cg.shard_junit(root, out, k, n).write_text(f'<testsuites><testsuite name="p">{xml}</testsuite></testsuites>')
    return out


@pytest.mark.covers("FR-01.17/AC08")
def test_gather_merges_shards_into_the_one_planned_report(tmp_path):
    out = _shard(tmp_path, 1, 2, ["a.py"], ["a.py", "b.py"], ["t1"])
    _shard(tmp_path, 2, 2, ["b.py"], ["a.py", "b.py"], ["t2", "t3"])
    assert gatherer.merge_root(tmp_path, "r/tests", 2, out) == 3
    assert Path(out).read_text(encoding="utf-8").count("<testcase") == 3


@pytest.mark.parametrize("second, needle", [
    ({"files": ["b.py"], "cases": ["t1"]}, "ran in two shards"),
    ({"files": ["b.py"], "cases": []}, "no test case"),
    ({"files": ["a.py"], "cases": ["t2"]}, "exactly once"),
    ({"files": ["b.py"], "cases": ["t2"], "digest": "other"}, "DIFFERENT collections"),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_gather_refuses_a_shard_set_that_is_not_one_clean_run(tmp_path, second, needle):
    out = _shard(tmp_path, 1, 2, ["a.py"], ["a.py", "b.py"], ["t1"])
    _shard(tmp_path, 2, 2, second["files"], ["a.py", "b.py"], second["cases"], second.get("digest", "d"))
    with pytest.raises(cg.CiGroupsError, match=needle):
        gatherer.merge_root(tmp_path, "r/tests", 2, out)


@pytest.mark.parametrize("prolog", [
    '<!DOCTYPE t [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]>',  # entity expansion (a bomb's shape)
    '<!DOCTYPE t SYSTEM "file:///etc/passwd">',  # an external reference
])
@pytest.mark.covers("FR-01.17/AC09")
def test_gather_refuses_a_shard_report_with_a_dtd_instead_of_expanding_it(tmp_path, prolog):
    """trg-befa96e1: a shard report is an artifact another job uploaded; DTDs and entities
    are refused (defusedxml), never expanded or fetched - pytest's JUnit has neither."""
    out = _shard(tmp_path, 1, 1, ["a.py"], ["a.py"], ["t1"])
    xml = cg.shard_junit(tmp_path, out, 1, 1)
    xml.write_text(prolog + xml.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(cg.CiGroupsError, match="not a plain JUnit report"):
        gatherer.merge_root(tmp_path, "r/tests", 1, out)


@pytest.mark.covers("FR-01.17/AC08")
def test_gather_fails_when_a_leg_left_no_sentinel_or_lost_a_lane_report(tmp_path):
    cfg = cg.parse({"groups": {"a": {"roots": ["a/tests"]}, "i": {"roots": ["i/tests"], "tasks": ["slow-lane"]}},
                    "slow_lane": {"i/tests": "slow"}})
    plan = tmp_path / "plan.json"
    plan.write_text("[]")
    sentinel = cg.leg_sentinel(tmp_path, "a", 1, 1)
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text(json.dumps({"lane_reports": [], "failed": []}))
    with pytest.raises(cg.CiGroupsError, match="matrix leg i left no sentinel"):
        gatherer.gather(tmp_path, cfg, plan)
    cg.leg_sentinel(tmp_path, "i", 1, 1).write_text(json.dumps({"lane_reports": [".ci-junit/lanes/slow-i.xml"]}))
    with pytest.raises(cg.CiGroupsError, match="lost reports"):
        gatherer.gather(tmp_path, cfg, plan)
    (tmp_path / ".ci-junit" / "lanes").mkdir(parents=True)
    (tmp_path / ".ci-junit" / "lanes" / "slow-i.xml").write_text("<testsuites/>")
    assert gatherer.gather(tmp_path, cfg, plan)[-1] == "all 2 matrix leg(s) reported"


# ---------------------------------------------------------------- shrink-only

def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.mark.covers("FR-01.17/AC08")
def test_the_retired_known_broken_list_is_refused_now_but_read_past_in_a_base(tmp_path):
    """The map no longer takes `known_broken` (a failing test is fixed, never listed) - yet the lane
    ratchet must still read a base revision that carried one, or the PR removing it could not pass."""
    repo = tmp_path
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    conf = repo / "shipwright_test_config.json"

    def write(extra):
        conf.write_text(json.dumps({"suite": {"ci_groups": {**_cfg(), **extra}}}))

    write({"known_broken": {"a/tests/t.py::x": "trg-0123abcd"}})
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "base")
    base = _git(repo, "rev-parse", "HEAD")
    with pytest.raises(cg.CiGroupsError, match="no longer takes"):
        cg.load(repo)
    write({})
    assert gatherer.check_lanes(repo, cg.load(repo), base)[0] == 0, "removing the list passes"
    assert gatherer.check_lanes(repo, cg.load(repo), "0" * 40)[0] == 0, "a new ref is the bootstrap"


@pytest.mark.covers("FR-01.17/AC08")
@pytest.mark.parametrize("change, needle", [
    ({"lane_exempt": {"a/tests": {"deselects": "not slow", "runs_in": "elsewhere"}}}, "lane_exempt roots added"),
    ({"slow_lane": {}}, "slow_lane roots removed"),
    ({"slow_lane": {"a/tests": "slow and not cross_plugin"}}, "slow_lane expressions changed"),
])
def test_a_lane_may_not_be_dropped_or_exempted_past_the_base(tmp_path, change, needle):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.invalid")
    _git(tmp_path, "config", "user.name", "t")
    conf = tmp_path / "shipwright_test_config.json"
    base = {"groups": {"g": {"roots": ["a/tests"], "tasks": ["slow-lane"]}}, "slow_lane": {"a/tests": "slow"}}
    conf.write_text(json.dumps({"suite": {"ci_groups": base}}))
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-qm", "base")
    sha = _git(tmp_path, "rev-parse", "HEAD")
    head = {**base, **change}
    if not head["slow_lane"] or "lane_exempt" in change:  # the head drops the root's lane
        head = {**head, "slow_lane": {}, "groups": {"g": {"roots": ["a/tests"]}}}
    conf.write_text(json.dumps({"suite": {"ci_groups": head}}))
    rc, msg = gatherer.check_lanes(tmp_path, cg.load(tmp_path), sha)
    assert rc == 1 and needle in msg
