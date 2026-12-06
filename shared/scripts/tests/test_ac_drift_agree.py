"""The agreement rule and the touched-by-the-change selection of the drift reviewer (intent pyramid U3b). No model is called: a stub plays it."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib import ac_drift_agree as ag  # noqa: E402
from lib import ac_drift_review as rv  # noqa: E402
from lib import ac_drift_touched as tc  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.10")  # advisory drift information; no AC is claimed

AGENT = Path(__file__).resolve().parents[3] / "plugins" / "shipwright-compliance" / "agents" / "ac-drift-reviewer.md"
CAPS = {"CAP-01": "Build apps.", "CAP-06": "Plug in technology rules.", "CAP-07": "Other."}
CATALOG = {"acs": {"FR-01.01.AC01": "- [AC01] Phases run in order.", "FR-01.01.AC02": "- [AC02] Profile rules apply."},
           "titles": {"FR-01.01": "Pipeline"}, "fr_text": {"FR-01.01": "Run it."}}
INTENT = {"caps": CAPS, "fr_caps": {"FR-01.01": "CAP-01"}, "non_goals": {}}
SUMMARY = "The criteria require ordered phases. They also require stack profile rules to be applied."
FINE = {"verdict": "consistent", "kind": None, "cap": None, "non_goal": None, "theme": "", "reason": "On topic."}


def _drift(theme, cap="CAP-06", kind="other_cap"):
    return {"verdict": "drift", "kind": kind, "cap": cap, "non_goal": None, "theme": theme, "reason": "Fits another capability."}


def _stub(*answers):
    seen, queue = [], list(answers)

    def run(user):
        seen.append(user)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return {"text": json.dumps(item), "meta": {}}
    run.seen, run.queue = seen, queue
    return run


def _read(*answers):
    """One reading's two answers per item: (summary, verdict answer)."""
    flat = []
    for a in answers:
        flat += [{"summary": SUMMARY}, a]
    return _stub(*flat)


@pytest.mark.parametrize("a,b,same", [
    ("Technology profile lookup, architecture rules, lint", "Technology profiles lookup, validation, architecture rules, named stack profiles", True),
    ("Customs holds, inspection, broker release", "Container customs-hold and release process (holds, broker notices, inspections)", True),
    ("Credit notes with their own numbering series, and an auditor export", "Credit notes with their own linked numbered series, plus an auditor export", True),
    ("Payroll export of approved timesheets", "Host pre-registration of expected visitors", False),
    ("Dashboard stack-row risk highlighting", "Refrigerated container monitoring, alarms, cold-chain risk, stack", False),
    ("", "Anything at all", False),
    ("Parallel test gates and merge rules", "Test gate runs, merge rule for the host", True),                  # gates/gate, rules/rule
    ("Named stack profiles", "Naming a stack profile", True),
    ("Capabilities and dependencies", "Capability, dependency", True),                                         # ies/y
    ("Processes and access", "Process, accesses", True),                                                      # a word ending in ss keeps it
    ("Validation of migrations", "Validate, migrate", True),                                                   # ation/ate
    ("CI gate checks", "CI pipeline stages", False),                                                           # short tokens count; one shared word of three is not enough
    ("E2E tests of login", "unit tests of billing", False),
])
def test_two_themes_are_the_same_when_enough_content_stems_agree(a, b, same):
    assert ag.same_theme({"cap": None, "non_goal": None, "theme": a}, {"cap": None, "non_goal": None, "theme": b}) is same


def test_the_same_capability_or_non_goal_is_the_same_theme_whatever_the_wording():
    assert ag.same_theme({"cap": "CAP-06", "theme": "alpha"}, {"cap": "CAP-06", "theme": "beta"})
    assert ag.same_theme({"cap": None, "non_goal": "NG-01", "theme": "alpha"}, {"cap": None, "non_goal": "NG-01", "theme": "beta"})
    assert not ag.same_theme({"cap": "CAP-06", "theme": "alpha"}, {"cap": "CAP-07", "theme": "beta"})


def test_an_agreed_finding_needs_two_readings_and_makes_a_card():
    run = _read(_drift("Profile rules and lint"), _drift("Profile rules lookup"))
    res = ag.review_fr_agreed("FR-01.01", CATALOG, INTENT, run, ["FR-01.01.AC02"])
    assert res["status"] == "checked" and res["verdict"] == "drift" and res["agreement"] == "agreed" and len(res["passes"]) == 2
    assert len(res["calls"]) == 4 and res["second_theme"] == "Profile rules lookup" and not run.queue
    card = rv.card_fields(res, "Pipeline", "Run it.", CAPS)
    assert card and "Second, independent reading" in card["detail"] and "Profile rules lookup" in card["detail"]


def test_a_theme_named_by_one_reading_alone_is_dropped():
    one_alone = ag.review_fr_agreed("FR-01.01", CATALOG, INTENT, _read(_drift("Profile rules"), FINE))
    assert one_alone["verdict"] == "disputed" and one_alone["agreement"] == "second_pass_consistent" and rv.card_fields(one_alone, "t", "d", CAPS) is None
    differ = ag.review_fr_agreed("FR-01.01", CATALOG, INTENT, _read(_drift("Profile rules", "CAP-06"), _drift("Visitor badges", "CAP-07")))
    assert differ["verdict"] == "disputed" and differ["agreement"] == "themes_differ" and rv.card_fields(differ, "t", "d", CAPS) is None


def test_a_first_reading_that_finds_nothing_costs_two_calls_and_ends_there():
    run = _read(FINE)
    res = ag.review_fr_agreed("FR-01.01", CATALOG, INTENT, run)
    assert res["verdict"] == "consistent" and res["agreement"] == "first_pass_consistent" and len(res["passes"]) == 1 and len(run.seen) == 2


def test_a_reading_that_cannot_be_completed_is_not_checked_and_writes_nothing():
    boom = rv.ModelCallError("claude CLI timed out")
    first_fails = ag.review_fr_agreed("FR-01.01", CATALOG, INTENT, _stub(boom, boom))
    assert first_fails["status"] == "not_checked" and first_fails["agreement"] == "not_checked" and rv.card_fields(first_fails, "t", "d", CAPS) is None
    second_fails = ag.review_fr_agreed("FR-01.01", CATALOG, INTENT, _stub({"summary": SUMMARY}, _drift("Profile rules"), boom, boom))
    assert second_fails["status"] == "not_checked" and second_fails["reason"].startswith("second reading:") and rv.card_fields(second_fails, "t", "d", CAPS) is None


def test_the_second_reading_is_a_fresh_pair_that_never_sees_the_first_answer():
    run = _read(_drift("Profile rules"), _drift("Profile rules"))
    ag.review_fr_agreed("FR-01.01", CATALOG, INTENT, run)
    assert len(run.seen) == 4 and "MODE: back_translate" in run.seen[2] and "Second" not in run.seen[2] + run.seen[3]


def test_the_summary_limits_in_the_agent_file_are_the_limits_code_enforces():
    text = AGENT.read_text(encoding="utf-8")
    sentences, chars = re.search(r"at most (\d+) sentences in all, at most (\d+) characters in all", text).groups()
    assert (int(sentences), int(chars)) == (rv.SUMMARY_SENTENCES_MAX, rv.SUMMARY_MAX)
    assert str(rv.THEME_MAX) in text and str(rv.REASON_MAX) in text


OLD = {"acs": {"FR-01.01.AC01": "a", "FR-01.01.AC02": "b", "FR-01.02.AC01": "c", "FR-01.03.AC01": "d"},
       "titles": {"FR-01.01": "One", "FR-01.02": "Two", "FR-01.03": "Three"}, "fr_text": {"FR-01.01": "x", "FR-01.02": "y", "FR-01.03": "z"}}
NEW = {"acs": {"FR-01.01.AC01": "a", "FR-01.01.AC02": "b", "FR-01.01.AC03": "new", "FR-01.02.AC01": "c changed", "FR-01.03.AC01": "d", "FR-01.04.AC01": "e", "FR-01.05.AC01": "f"},
       "titles": {"FR-01.01": "One", "FR-01.02": "Two", "FR-01.03": "Three", "FR-01.04": "Four", "FR-01.05": "Five"},
       "fr_text": {"FR-01.01": "x", "FR-01.02": "y", "FR-01.03": "z changed", "FR-01.04": "w", "FR-01.05": "v"}}


def test_the_spec_source_names_added_reworded_removed_and_new_requirements():
    found = tc.from_specs(OLD, NEW)
    assert set(found) == {"FR-01.01", "FR-01.02", "FR-01.03", "FR-01.04", "FR-01.05"}
    assert "1 criteria added" in found["FR-01.01"] and "1 criteria reworded" in found["FR-01.02"]
    assert found["FR-01.03"] == ["name or description changed"] and found["FR-01.04"] == ["new requirement"]
    assert "1 criteria removed" in tc.from_specs(NEW, OLD)["FR-01.01"]
    assert tc.from_specs(OLD, OLD) == {} and set(tc.from_specs(None, OLD)) == {"FR-01.01", "FR-01.02", "FR-01.03"}


def test_event_and_diff_sources_ignore_headers_junk_and_foreign_ids():
    assert set(tc.from_event({"affected_frs": ["FR-01.02", "nonsense", 5], "new_frs": ["FR-01.04"]})) == {"FR-01.02", "FR-01.04"}
    assert tc.from_event(None) == {} and tc.from_event({"affected_frs": "FR-01.01"}) == {}
    diff = "diff --git a/x b/x\n--- a/FR-09.01.txt\n+++ b/FR-09.02.txt\n@@ -1 +1 @@\n-# covers FR-01.01/AC01\n+# covers FR-01.02/AC03 and FR-01.30\n context FR-01.05\n"
    assert set(tc.from_diff(diff)) == {"FR-01.01", "FR-01.02", "FR-01.30"}
    real = "diff --git a/q.sql b/q.sql\n--- a/q.sql\n+++ b/q.sql\n@@ -1 +1 @@\n--- FR-01.02 old comment\n+++ FR-01.03 new comment\n"
    assert set(tc.from_diff(real)) == {"FR-01.02", "FR-01.03"}                                  # content lines that start with -- or ++ are content


def test_select_merges_sources_orders_by_priority_caps_and_reports_the_rest():
    spec, event, mention = {"FR-01.02": ["x"], "FR-01.04": ["y"]}, {"FR-01.02": ["e"], "FR-01.03": ["e"]}, {"FR-01.01": ["m"], "FR-01.30": ["gone"]}
    picked = tc.select(spec, event, mention, NEW)
    assert [e["fr"] for e in picked["frs"]] == ["FR-01.02", "FR-01.04", "FR-01.03", "FR-01.01"]          # spec, event, mention; an unknown FR never appears
    assert picked["frs"][0]["sources"] == ["spec", "event"] and picked["over_limit"] == []
    capped = tc.select(spec, event, mention, NEW, limit=2)
    assert [e["fr"] for e in capped["frs"]] == ["FR-01.02", "FR-01.04"] and capped["over_limit"] == ["FR-01.03", "FR-01.01"]


FIX = Path(__file__).resolve().parent / "fixtures" / "ac_drift"
_CASES = {"shipwright_catalog": "shipwright_catalog.md", "webui_seeded": "webui_seeded.md", "webui_themed": "webui_themed.md",
          "leadwright_seeded": "leadwright_seeded.md", "leadwright_themed": "leadwright_themed.md"}


@pytest.mark.parametrize("key", sorted(_CASES))
def test_the_change_that_adds_a_known_deviation_reaches_its_requirement_and_an_unrelated_change_does_not(key):
    """The five known cases (calibration of U3b): 'touched by the diff' reaches the requirement exactly when the change touches it."""
    from lib import ac_catalog
    label = json.loads((FIX / "labels.json").read_text(encoding="utf-8"))[key]
    text = (FIX / _CASES[key]).read_text(encoding="utf-8")
    acs, titles = ac_catalog.parse_catalog(text)
    new = {"acs": acs, "titles": titles, "fr_text": {}}
    before = {**new, "acs": {i: t for i, t in acs.items() if i not in label["seeded"]}}
    assert label["fr"] in tc.from_specs(before, new)                                    # the change that brought the foreign criteria in
    unrelated = {**new, "acs": {**acs, "FR-99.99.AC01": "x"}, "titles": {**titles, "FR-99.99": "y"}}
    assert label["fr"] not in tc.from_specs(new, unrelated)   # a change elsewhere does not reach it: a drift already in place waits for the next touch
