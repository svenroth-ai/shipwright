"""Drift check in code, layers D1-D3 (intent pyramid U3a). In-process, deterministic, no process spawned.

Fixtures (``fixtures/ac_drift/``): ``shipwright_catalog.md`` is FR-01.01..FR-01.09 verbatim (FR-01.01 AC13-38 are the known drift;
the others are clean); ``webui_seeded`` (8 criteria from one donor FR) and ``webui_themed`` (a themed block from one donor FR) are
copies of public webui text with drift seeded in. ``leadwright_seeded`` / ``leadwright_themed`` are SYNTHETIC: invented harbour text in
the table shape and seeding pattern of a private repo (13 own criteria + 8 interleaved from a donor FR), no text from that repo. The held-out
four were NEVER used to choose a threshold (``config/ac_drift.json``); their tests pin what was measured once.
``terse_coherent.md`` is a DEV fixture (a clean FR with a terse name); it chose ``thin_anchor_max_terms`` together with the shipwright catalog.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib import ac_catalog, ac_drift, ac_drift_fit  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.10")  # advisory drift evidence for the audit; no AC is claimed

FIXTURES = Path(__file__).parent / "fixtures" / "ac_drift"
LABELS = json.loads((FIXTURES / "labels.json").read_text(encoding="utf-8"))
INTENT = json.loads((FIXTURES / "intent_fixture.json").read_text(encoding="utf-8"))
HELD_OUT = ("webui_seeded", "webui_themed", "leadwright_seeded", "leadwright_themed")


def _load(name: str, shuffle: int | None = None):
    text = (FIXTURES / f"{name}.md").read_text(encoding="utf-8")
    acs, titles = ac_catalog.parse_catalog(text)
    fr_text = {k: v["description"] for k, v in ac_catalog.parse_fr_table(text).items()}
    if shuffle is not None:
        ids = list(acs)
        random.Random(shuffle).shuffle(ids)
        acs = {i: acs[i] for i in ids}
    return acs, titles, fr_text


def _config(**d1) -> dict:
    cfg = ac_drift.load_config()
    cfg["d1"].update(d1)
    return cfg


def _routed(name: str, shuffle=None, config=None) -> list[str]:
    acs, titles, fr_text = _load(name, shuffle)
    return [r["fr"] for r in ac_drift.routed(ac_drift.analyse_frs(acs, titles, fr_text, config))]


def test_known_drift_routes_in_order_and_shuffled_and_clean_frs_do_not():
    assert _routed("shipwright_catalog") == ["FR-01.01"]
    assert _routed("shipwright_catalog", shuffle=7) == ["FR-01.01"]
    assert _routed("shipwright_catalog", shuffle=2026) == ["FR-01.01"]


def test_the_shipped_second_signal_is_the_order_free_one_chosen_by_the_shuffled_fixture():
    """S5 (change point) needs one contiguous block: it routes in order but loses the FR once the criteria are shuffled."""
    assert ac_drift.load_config()["d1"]["second_signal"] == "loo_centroid"
    change_point = _config(second_signal="change_point")
    assert "FR-01.01" in _routed("shipwright_catalog", config=change_point)
    assert "FR-01.01" not in _routed("shipwright_catalog", shuffle=7, config=change_point)


def test_inflections_meet_in_one_term():
    assert ac_drift.terms("profile") == ac_drift.terms("profiles") == ac_drift.terms("PROFILES.")
    assert ac_drift.terms("changed changes change") == ["chang"] * 3


def test_an_fr_without_name_and_description_is_not_assessed_never_routed():
    text = "- (E) Given a ledger run, when the ledger posts the export report, then the export report is stored."
    acs = {f"FR-09.01.AC{n:02d}": text for n in range(1, 10)}
    assert ac_drift.analyse_frs(acs, {}, {}) == []
    assert len(ac_drift.analyse_frs(acs, {"FR-09.01": "Ledger"}, {})) == 1


def test_flagged_criteria_are_the_drift_block_with_evidence():
    acs, titles, fr_text = _load("shipwright_catalog")
    route = next(r for r in ac_drift.analyse_frs(acs, titles, fr_text) if r["fr"] == "FR-01.01")
    drift_ids = set(LABELS["shipwright_catalog"]["seeded"])
    assert len(set(route["flagged"]) & drift_ids) >= 15
    assert len(set(route["flagged"]) - drift_ids) <= 2  # the pipeline criteria AC01-AC08 stay unflagged
    assert {"profil", "architectur"} & set(route["themes"])  # stems
    first = route["evidence"][route["flagged"][0]]
    assert len(first["burst_terms"]) >= 3 and {"anchor_fit", "centroid"} <= set(first)


def test_every_threshold_is_read_from_the_one_config_file():
    assert _routed("shipwright_catalog", config=_config(route_min_flagged=99)) == []
    assert _routed("shipwright_catalog", config=_config(route_min_share=0.95)) == []
    assert _routed("shipwright_catalog", config=_config(min_acs=99)) == []
    assert set(ac_drift.load_config()) == {"_comment", "d1", "d2"}


@pytest.mark.parametrize("name", HELD_OUT)
def test_held_out_d1_recall_limit_is_recorded_not_hidden(name):
    """The unit's "held-out seeds route" is NOT met: D1 routes none of the four seeded FRs (measured once, never tuned; ADR table).

    This pins the measurement. A better detector turns it red on purpose: update the ADR table and this test together.
    """
    assert _routed(name) == []
    assert _routed(name, shuffle=7) == []


def test_d1_flags_only_a_theme_that_repeats_so_scattered_seeds_stay_below_the_route():
    acs, titles, fr_text = _load("webui_seeded")
    route = next(r for r in ac_drift.analyse_frs(acs, titles, fr_text) if r["fr"] == LABELS["webui_seeded"]["fr"])
    assert len(route["flagged"]) < 6 and not route["routed"]


def test_dedup_gives_one_finding_per_fr_with_every_evidence():
    merged = ac_drift.merge_evidence(
        D1={"FR-01.01": "17 of 32", "FR-01.05": "6 of 9"}, I10={"FR-01.01": "2 groups", "FR-01.07": "3 groups"}, D2={"FR-01.01": "5 elsewhere"},
    )
    assert [m["fr"] for m in merged] == ["FR-01.01", "FR-01.05", "FR-01.07"]
    both = merged[0]["evidence"]
    assert both == {"D1": "17 of 32", "I10": "2 groups", "D2": "5 elsewhere"}
    assert ac_drift.merge_evidence() == []


def _d2(name: str, with_intent: bool = True):
    acs, titles, fr_text = _load(name)
    intent = INTENT[name] if with_intent else {}
    report = ac_drift_fit.fit_report(acs, titles, fr_text, intent.get("caps"), intent.get("fr_caps"), intent.get("non_goals"))
    return report, set(LABELS[name]["seeded"]), LABELS[name]["fr"]


def test_d2_per_criterion_precision_recall_is_reported_on_the_known_case():
    report, positives, fr = _d2("shipwright_catalog")
    flagged = {r["ac"] for r in report}
    whole = ac_drift_fit.precision_recall(flagged, positives)
    in_fr = ac_drift_fit.precision_recall({a for a in flagged if ac_drift.fr_of(a) == fr}, positives)
    # Measured: precision 10 of 25 flagged (0.40), recall 10 of 19 (0.53), in-FR precision 10 of 15 (0.67). The precision floor EQUALS the
    # measured value (an exact pin on an integer ratio: no float noise, no margin); the recall and in-FR floors have a margin below it.
    assert whole["precision"] >= 0.4 and whole["recall"] >= 0.4, whole
    assert in_fr["precision"] >= 0.6, in_fr
    assert all(r["kinds"] and set(r["evidence"]) == set(r["kinds"]) for r in report)


@pytest.mark.parametrize("name", HELD_OUT)
def test_d2_per_criterion_precision_recall_on_held_out_seeds(name):
    """Floors under what was measured once on these seeds, over the WHOLE fixture catalog (precision 0.33-0.73, recall 0.40-1.00)."""
    report, positives, fr = _d2(name)
    whole = ac_drift_fit.precision_recall({r["ac"] for r in report}, positives)
    in_fr = ac_drift_fit.precision_recall({r["ac"] for r in report if r["fr"] == fr}, positives)
    assert whole["precision"] >= 0.3 and whole["recall"] >= 0.35, whole
    assert in_fr["precision"] >= 0.6, in_fr


def test_d2_without_intent_reports_only_the_fr_part():
    report, _positives, _fr = _d2("webui_themed", with_intent=False)
    assert report and {k for r in report for k in r["kinds"]} == {"other_fr"}  # the FR part alone still reports, and only that kind


def test_d2_non_goal_hit_needs_shared_words_and_names_them():
    acs = {"FR-01.01.AC01": "- (E) Given an operator, when it opens a terminal and runs a command, then output is shown.",
           "FR-01.01.AC02": "- (E) Given an operator, when it reads its profile, then the profile is shown."}
    report = ac_drift_fit.fit_report(acs, {"FR-01.01": "Operators"}, None, non_goals=["The product does not give an operator a terminal or a command line."])
    hits = {r["ac"]: r["evidence"]["non_goal"]["terms"] for r in report if "non_goal" in r["kinds"]}
    assert set(hits) == {"FR-01.01.AC01"} and {"terminal", "command"} <= set(hits["FR-01.01.AC01"])


def test_every_float_sum_is_order_free_so_a_shuffled_catalog_gives_identical_results():
    """Flags and evidence are identical to the 3 decimals the evidence carries. Exact identity ON another platform, right at a
    threshold, is not claimed (``math.fsum`` is exactly rounded, but ``log`` and ``sqrt`` are the platform's)."""
    acs, titles, fr_text = _load("shipwright_catalog")
    shuffled, _t, _f = _load("shipwright_catalog", shuffle=11)
    by_fr = lambda results: {r["fr"]: (sorted(r["flagged"]), r["evidence"]) for r in results}  # noqa: E731
    assert by_fr(ac_drift.analyse_frs(acs, titles, fr_text)) == by_fr(ac_drift.analyse_frs(shuffled, titles, fr_text))
    key = lambda report: sorted((r["ac"], tuple(r["kinds"]), str(r["evidence"])) for r in report)  # noqa: E731
    assert key(ac_drift_fit.fit_report(acs, titles, fr_text)) == key(ac_drift_fit.fit_report(shuffled, titles, fr_text))


def test_a_clean_fr_with_a_terse_name_still_routes_a_known_false_route_for_u3c():
    """DEV fixture (not held-out): every criterion of FR-08.01 is on topic, but its name is "Alerts" and its description "Alerts.".

    The delivery vocabulary is repeated and absent from the anchor, so 6 of 10 criteria are flagged and the FR routes. Thresholds are
    NOT changed for this (U3c item: a thin name/description reads as drift). The route carries ``anchor_terms``; I11 adds its "thin
    anchor" note when that is at most ``thin_anchor_max_terms``, a value chosen from the dev fixtures only.
    """
    acs, titles, fr_text = _load("terse_coherent")
    route = {r["fr"]: r for r in ac_drift.analyse_frs(acs, titles, fr_text)}
    assert route["FR-08.01"]["routed"] and len(route["FR-08.01"]["flagged"]) == 6
    assert not route["FR-08.02"]["routed"] and not route["FR-08.03"]["routed"]
    thin_max = ac_drift.load_config()["d1"]["thin_anchor_max_terms"]
    assert route["FR-08.01"]["anchor_terms"] <= thin_max < min(r["anchor_terms"] for r in route.values() if r["fr"] != "FR-08.01")
    known, kt, kf = _load("shipwright_catalog")
    fr0101 = next(r for r in ac_drift.analyse_frs(known, kt, kf) if r["fr"] == "FR-01.01")
    assert fr0101["anchor_terms"] > thin_max
