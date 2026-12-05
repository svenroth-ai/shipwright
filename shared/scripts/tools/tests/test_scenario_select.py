"""The scenario selection decision: cap, budget, ranking, dropped reasons (intent-pyramid U8a, FR-01.11/AC103)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.tools import scenario_reach as reach  # noqa: E402
from scripts.tools import scenario_select as sel  # noqa: E402
from scripts.tools.scenario_index import Binding  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC103")

LIMITS = sel.Limits(2, 5.0, 3, 3.0, frozenset(), {"SCN-03": 2.0, "SCN-04": 1.0, "SCN-05": 4.5, "SCN-06": 0.5})


def _world(test_names: dict[str, set[str]], frs: dict[str, set[str]] | None = None):
    """One bound test file per scenario (``t/<scn>/tests/test_x.py``) naming the given tokens."""
    g = reach.Graph()
    bound = {}
    for scn, toks in test_names.items():
        rel = f"t/{scn}/tests/test_x.py"
        g.test_tokens[rel] = frozenset(toks)
        g.test_frs[rel] = frozenset((frs or {}).get(scn, set()))
        bound[scn] = [Binding(rel)]
    return g, bound


def test_a_scenario_is_reached_when_its_test_names_the_changed_file():
    g, bound = _world({"SCN-03": {"release"}, "SCN-04": {"adopt"}})
    got = sel.select(["plugins/p/scripts/release.py"], bound, g, LIMITS)
    assert [r["scenario"] for r in got["reached"]] == ["SCN-03"]
    assert got["reached"][0]["by"] == [{"file": "plugins/p/scripts/release.py", "hop": 0}]
    assert [s["scenario"] for s in got["selected"]] == ["SCN-03"] and got["minutes_total"] == 2.0


def test_nothing_reached_selects_nothing():
    g, bound = _world({"SCN-03": {"release"}})
    got = sel.select(["docs/guide.md"], bound, g, LIMITS)
    assert got["reached"] == [] and got["selected"] == [] and got["dropped"] == []


def test_the_cap_takes_the_two_best_and_names_the_rest_as_dropped():
    g, bound = _world({s: {"shared"} for s in ("SCN-03", "SCN-04", "SCN-06")})
    got = sel.select(["shared/scripts/shared.py"], bound, g, LIMITS)
    assert len(got["reached"]) == 3 and len(got["selected"]) == 2
    # equal reach: the two cheapest runs come first, the dearest is the one left out
    assert [s["scenario"] for s in got["selected"]] == ["SCN-06", "SCN-04"]
    assert got["dropped"] == [{"scenario": "SCN-03", "reason": "cap of 2 scenarios reached"}]


def test_the_budget_drops_a_scenario_that_does_not_fit_but_a_cheaper_one_still_can():
    g, bound = _world({"SCN-03": {"shared"}, "SCN-05": {"shared"}, "SCN-06": {"shared"}})
    got = sel.select(["shared/scripts/shared.py"], bound, g, LIMITS)
    # equal reach: the cheaper run ranks first (SCN-06 0.5, SCN-03 2.0), SCN-05 (4.5) is the one left out
    assert [s["scenario"] for s in got["selected"]] == ["SCN-06", "SCN-03"]
    assert got["dropped"][0]["scenario"] == "SCN-05" and "cap of 2" in got["dropped"][0]["reason"]
    one = sel.Limits(3, 5.0, 3, 3.0, frozenset(), LIMITS.minutes)
    got = sel.select(["shared/scripts/shared.py"], bound, g, one)
    assert [s["scenario"] for s in got["selected"]] == ["SCN-06", "SCN-03"]
    assert "does not fit the 5.0 min budget" in got["dropped"][0]["reason"]
    assert got["minutes_total"] <= 5.0


def test_a_nearer_hop_and_more_changed_files_rank_higher():
    g, bound = _world({"SCN-03": {"near"}, "SCN-04": {"far"}})
    g.code_tokens["shared/mid.py"] = frozenset({"deep"})
    g.by_token["deep"] = {"shared/mid.py"}
    g.test_tokens["t/SCN-04/tests/test_x.py"] = frozenset({"mid"})
    got = sel.select(["shared/near.py", "shared/deep.py"], bound, g, LIMITS)
    top = got["reached"][0]
    assert top["scenario"] == "SCN-03" and top["by"][0]["hop"] == 0
    assert [r["scenario"] for r in got["reached"]] == ["SCN-03", "SCN-04"]


def test_fr_overlap_ranks_before_reach():
    g, bound = _world({"SCN-03": {"shared"}, "SCN-04": {"shared"}}, {"SCN-04": {"FR-01.19"}})
    got = sel.select(["shared/shared.py"], bound, g, LIMITS, frozenset({"FR-01.19"}))
    assert [r["scenario"] for r in got["reached"]] == ["SCN-04", "SCN-03"]
    assert got["reached"][0]["fr_overlap"] == 1


def test_the_same_change_always_picks_the_same_scenarios():
    g, bound = _world({s: {"shared"} for s in ("SCN-03", "SCN-04", "SCN-06")})
    runs = [sel.select(["shared/shared.py"], bound, g, LIMITS) for _ in range(3)]
    assert runs[0] == runs[1] == runs[2]


def test_a_bound_scenario_without_minutes_takes_the_default_never_zero():
    assert LIMITS.minutes_of("SCN-99") == 3.0


@pytest.mark.parametrize("rel,root", [
    ("integration-tests/test_a.py", "integration-tests"), ("shared/tests/test_a.py", "shared/tests"),
    ("plugins/shipwright-x/tests/golden/test_a.py", "plugins/shipwright-x/tests"),
    ("shared/scripts/tools/tests/test_a.py", "shared/scripts/tools/tests")])
def test_the_test_root_is_the_path_up_to_its_tests_folder(rel, root):
    assert sel.test_root_of(rel) == root


def test_runs_are_one_pytest_process_per_root_with_files_and_nodes():
    runs = sel.runs_for([Binding("shared/tests/test_a.py"), Binding("shared/tests/test_b.py", "TestB::test_q"),
                         Binding("integration-tests/test_c.py"), Binding("shared/tests/test_a.py")])
    assert runs == [{"root": "integration-tests", "args": ["integration-tests/test_c.py"]},
                    {"root": "shared/tests", "args": ["shared/tests/test_a.py", "shared/tests/test_b.py::TestB::test_q"]}]


def test_unbound_scenarios_are_carried_into_the_result_as_information():
    g, bound = _world({"SCN-03": {"release"}})
    got = sel.select(["x.py"], bound, g, LIMITS, unbound={"SCN-14": "hard to test"})
    assert got["unbound"] == {"SCN-14": "hard to test"} and got["schema"] == 1


def test_bookkeeping_paths_are_ignored_and_counted_not_matched():
    g, bound = _world({"SCN-03": {"plan"}})
    limits = sel.Limits(2, 5.0, 3, 3.0, frozenset(), {"SCN-03": 2.0}, (".shipwright/",))
    got = sel.select([".shipwright/planning/plan.md"], bound, g, limits)
    assert got["reached"] == [] and got["changed_files"] == 1 and got["bookkeeping_files_ignored"] == 1


def test_a_module_with_an_ignored_stem_is_blind_and_a_file_nobody_names_is_unreached():
    g, bound = _world({"SCN-03": {"release"}})
    limits = sel.Limits(2, 5.0, 3, 3.0, frozenset({"config"}), {"SCN-03": 2.0})
    got = sel.select(["shared/scripts/lib/config.py", "shared/scripts/lib/orphan.py", "plugins/p/scripts/release.py"],
                     bound, g, limits)
    assert got["blind"] == ["shared/scripts/lib/config.py"]
    assert got["unreached"] == ["shared/scripts/lib/orphan.py"]
    assert [r["scenario"] for r in got["reached"]] == ["SCN-03"]
