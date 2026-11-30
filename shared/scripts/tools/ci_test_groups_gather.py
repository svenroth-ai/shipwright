"""Gather-job half of `ci_test_groups.py`: prove every matrix leg ran, fold shard reports.

Split out of the CLI to keep both under the 300-line budget. Pure file work - no pytest,
no subprocess - so the gather job (`Python (lint + test)`) can run it on plain `uv run`.
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET  # nosec B405 - BUILDS the merged report; never parses
from pathlib import Path

_SHARED = Path(__file__).resolve().parents[2]
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))
from scripts.lib import ci_groups as cg  # noqa: E402


def junit_out(plan_path: Path, rel_root: str) -> str:
    for e in json.loads(Path(plan_path).read_text(encoding="utf-8")):
        if e["rel_root"] == rel_root:
            return e["junit_out"]
    raise cg.CiGroupsError(f"{rel_root} is not in {plan_path}")


def merge_root(project_root: Path, rel_root: str, n: int, out: str) -> int:
    """Fold one root's `n` shard reports into `out`; returns the test-case count."""
    records = []
    for k in range(1, n + 1):
        rec, xml = cg.shard_record(project_root, rel_root, k, n), cg.shard_junit(project_root, out, k, n)
        if not rec.is_file() or not xml.is_file():
            raise cg.CiGroupsError(f"shard {k}/{n} of {rel_root} left no report ({xml.name}) - it did not run")
        records.append((json.loads(rec.read_text(encoding="utf-8")), xml))
    if len({r["digest"] for r, _ in records}) != 1:
        raise cg.CiGroupsError(f"the shards of {rel_root} partitioned DIFFERENT collections (collection "
                               "drifted between legs) - re-run the workflow")
    if sorted(f for r, _ in records for f in r["files"]) != records[0][0]["all"]:
        raise cg.CiGroupsError(f"the shards of {rel_root} do not cover its files exactly once")
    # Parsing goes through defusedxml (trg-befa96e1): a shard report is an artifact another
    # job uploaded - input, not our own output. A DOCTYPE (forbid_dtd), an entity or an
    # external reference is refused, never expanded or fetched; pytest's JUnit has none.
    # Imported here so only the gather step needs it (root pyproject dependency).
    from defusedxml import DefusedXmlException
    from defusedxml.ElementTree import ParseError, parse as _safe_parse
    merged, seen = ET.Element("testsuites"), set()
    for _, xml in records:
        try:
            top = _safe_parse(xml, forbid_dtd=True).getroot()
        except (DefusedXmlException, ParseError) as exc:
            raise cg.CiGroupsError(f"{xml.name} is not a plain JUnit report ({exc}) - refused") from exc
        cases = 0
        for suite in ([top] if top.tag == "testsuite" else list(top.iter("testsuite"))):
            for case in suite.iter("testcase"):
                key = (case.get("classname"), case.get("name"))
                if key in seen:
                    raise cg.CiGroupsError(f"{rel_root}: test {key} ran in two shards")
                seen.add(key)
                cases += 1
            merged.append(suite)
        if not cases:
            raise cg.CiGroupsError(f"{xml.name} holds no test case - a shard that ran nothing is not a pass")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(merged).write(out, encoding="utf-8", xml_declaration=True)
    return len(seen)


def gather(project_root: Path, cfg: cg.CiGroups, plan_path: Path) -> list[str]:
    """Every leg's sentinel + lane reports present, every sharded root merged. Returns log lines."""
    lines = []
    legs = cg.matrix(cfg)
    for leg in legs:
        sentinel = cg.leg_sentinel(project_root, leg["group"], leg["shard"], leg["shards"])
        if not sentinel.is_file():
            raise cg.CiGroupsError(f"matrix leg {leg['title']} left no sentinel - it never finished")
        data = json.loads(sentinel.read_text(encoding="utf-8"))
        lost = [r for r in data.get("lane_reports", []) if not (Path(project_root) / r).is_file()]
        if lost or data.get("failed"):
            raise cg.CiGroupsError(f"matrix leg {leg['title']}: failed={data.get('failed')} lost reports={lost}")
    for g in cfg.groups:
        if g.shards > 1:
            out = junit_out(plan_path, g.roots[0])
            lines.append(f"merged {g.shards} shard report(s) of {g.roots[0]}: "
                         f"{merge_root(project_root, g.roots[0], g.shards, out)} test case(s) -> {out}")
    lines.append(f"all {len(legs)} matrix leg(s) reported")
    return lines


def check_lanes(project_root: Path, cfg: cg.CiGroups, base_sha: str) -> tuple[int, str]:
    """What runs nowhere-gating may only shrink against the base: no new lane_exempt root, no
    slow_lane root dropped or its expression changed (each would let a change skip tests; a
    deliberate lane change is the repository owner's call)."""
    base = cg.ci_groups_at(project_root, base_sha)
    if base is None:
        return 0, "base revision has no suite.ci_groups map - the first map is the bootstrap"
    grown = {"lane_exempt roots added or changed": sorted(r for r in cfg.lane_exempt
                                                          if cfg.lane_exempt[r] != base.lane_exempt.get(r)),
             "slow_lane roots removed": sorted(set(base.slow_lane) - set(cfg.slow_lane)),
             "slow_lane expressions changed": sorted(r for r in base.slow_lane
                                                     if r in cfg.slow_lane and cfg.slow_lane[r] != base.slow_lane[r])}
    grown = {k: v for k, v in grown.items() if v}
    if grown:
        return 1, (f"ERROR: the tests CI skips may only shrink; this change has {grown}. Fix the tests "
                   "instead, or have the repository owner merge it past this gate deliberately.")
    return 0, "no lane dropped, changed or exempted against the base"
