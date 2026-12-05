"""Adopt writes intent as ASSUMPTIONS only (campaign intent-pyramid, U5).

What exists in the code is not what is wanted: every element lands as ``assumption``,
an existing ``intent.md`` is never rewritten, the FR table gets its ``Capability``
column and the spec its ``## Scenario paths`` table, and each element comes with the
plain question "is it meant to be like this?".

@FR-01.13
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from lib.derived_catalogue_doc import read_summary  # noqa: E402
from lib.enrichment_schema import EnrichmentValidationError, validate_enrichment  # noqa: E402
from lib.intent_artifacts import OPTIONS, finish_intent, plan_intent, questions_for  # noqa: E402
from lib.intent_enrichment import INTENT_REL, shared_intent_parser, validate_intent_block  # noqa: E402
from lib.spec_table import render_fr_table, render_scenario_paths  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.13/AC09")

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts" / "lib"))
from fr_table_reader import read_fr_rows  # noqa: E402
from fr_table_shape import FR_TABLE_HEADER, FR_TABLE_HEADER_WITH_CAPABILITY  # noqa: E402
from scenario_paths import parse_scenario_paths  # noqa: E402

BLOCK = {
    "intent": ["A small shop app that lets customers order flowers online."],
    "non_goals": ["It does not handle deliveries."],
    "capabilities": [
        {"name": "Order", "text": "A customer picks flowers and places an order.", "routes": ["/orders", "/cart/"]},
        {"name": "Browse", "text": "A customer looks through the catalogue.", "routes": ["/"]},
    ],
    "scenarios": [
        {"text": "A customer finds a bouquet and orders it.", "routes": ["/", "/cart", "/orders"]},
        {"text": "A customer only looks around.", "routes": ["/"]},
    ],
}


def _features() -> list[dict]:
    return [{"fr_id": f"FR-01.0{i}", "route": r, "label": r, "description": "d"}
            for i, r in enumerate(["/", "/cart", "/orders", "/admin"], start=1)]


def _catalogue(root: Path) -> None:
    from lib.derived_catalogue import summarize
    from lib.derived_catalogue_doc import write_summary
    write_summary(root, summarize(_features(), split_name="01-adopted"))


def test_fresh_intent_is_all_assumption_and_parses(tmp_path: Path) -> None:
    feats = _features()
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, feats)
    report = finish_intent(tmp_path, plan)
    doc = shared_intent_parser().parse_intent((tmp_path / INTENT_REL).read_text(encoding="utf-8"))
    statuses = {el["status"] for k in ("intent", "non_goals", "capabilities", "scenarios") for el in doc[k]}
    assert statuses == {"assumption"}
    assert [c["id"] for c in doc["capabilities"]] == ["CAP-01", "CAP-02"]
    assert report["status"] == "planned" and report["confirmed"] == 0 and report["assumption"] == report["elements"] == 6


def test_features_get_their_capability_and_unrouted_ones_stay_empty(tmp_path: Path) -> None:
    feats = _features()
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, feats)
    assert [f["capability"] for f in feats] == ["CAP-02", "CAP-01", "CAP-01", ""]
    assert (plan.assigned, plan.unassigned) == (3, 1)


def test_spec_side_column_and_paths_are_read_back_by_the_shared_readers(tmp_path: Path) -> None:
    feats = _features()
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, feats)
    table = render_fr_table(feats, split_name="01-adopted")
    assert table.splitlines()[0] == FR_TABLE_HEADER_WITH_CAPABILITY
    rows = {r.id: r.capability_cell for r in read_fr_rows(table + "\n\n" + render_scenario_paths(plan.paths))}
    assert rows == {"FR-01.01": "CAP-02", "FR-01.02": "CAP-01", "FR-01.03": "CAP-01", "FR-01.04": ""}
    paths = parse_scenario_paths(render_scenario_paths(plan.paths))
    assert [(p.scn, p.frs) for p in paths] == [("SCN-01", ("FR-01.01", "FR-01.02", "FR-01.03")), ("SCN-02", ("FR-01.01",))]


def test_without_an_intent_block_nothing_changes(tmp_path: Path) -> None:
    feats = _features()
    plan = plan_intent(tmp_path, "Flower Shop", None, feats)
    assert plan.status == "none" and all("capability" not in f for f in feats)
    assert render_fr_table(feats, split_name="01-adopted").splitlines()[0] == FR_TABLE_HEADER
    assert render_scenario_paths(plan.paths) == ""
    assert finish_intent(tmp_path, plan) == {"status": "none", "warnings": plan.warnings}
    assert "no `intent` block" in plan.warnings[0]
    assert not (tmp_path / INTENT_REL).exists() and not (tmp_path / ".shipwright" / "adopt").exists()


def test_an_existing_intent_md_is_kept_byte_for_byte_and_its_ids_are_reused(tmp_path: Path) -> None:
    existing = (
        "---\nintent_version: 1\nproduct: Flower Shop\n---\n\n## Intent\n\n- INT-01: Flowers online. [confirmed]\n\n"
        "## Capabilities\n\n- CAP-07 Order: Customers order. [confirmed]\n\n"
        "## Key scenarios\n\n- SCN-04: A customer finds a bouquet and orders it. [assumption]\n"
    )
    (tmp_path / ".shipwright" / "planning").mkdir(parents=True)
    (tmp_path / INTENT_REL).write_bytes(existing.encode())
    feats = _features()
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, feats)
    _catalogue(tmp_path)
    report = finish_intent(tmp_path, plan)
    assert (tmp_path / INTENT_REL).read_bytes() == existing.encode()
    assert report["status"] == "preserved_existing" and report["confirmed"] == 2
    assert [f["capability"] for f in feats] == ["", "CAP-07", "CAP-07", ""]
    assert plan.paths == [("SCN-04", ["FR-01.01", "FR-01.02", "FR-01.03"])]
    assert any("Browse" in w for w in plan.warnings) and any("SCN" not in w and "not in the existing" in w for w in plan.warnings)
    asked = [q["element"] for q in json.loads((tmp_path / ".shipwright/adopt/intent-questions.json").read_text(encoding="utf-8"))["questions"]]
    assert asked == ["SCN-04"]          # confirmed elements are not asked again


def test_a_reworded_existing_element_is_never_duplicated_and_the_miss_is_surfaced(tmp_path: Path) -> None:
    existing = (
        "---\nintent_version: 1\nproduct: Flower Shop\n---\n\n## Intent\n\n- INT-01: Flowers online. [confirmed]\n\n"
        "## Capabilities\n\n- CAP-07 Ordering: Customers order. [confirmed]\n\n"
        "## Key scenarios\n\n- SCN-04: A customer orders a bouquet. [confirmed]\n"
    )
    (tmp_path / ".shipwright" / "planning").mkdir(parents=True)
    (tmp_path / INTENT_REL).write_bytes(existing.encode())
    feats = _features()
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, feats)
    report = finish_intent(tmp_path, plan)
    assert all(f["capability"] == "" for f in feats) and plan.paths == []     # no id is minted for a renamed element
    assert (tmp_path / INTENT_REL).read_bytes() == existing.encode()
    assert report["unassigned_frs"] == 4 and len(plan.warnings) >= 3
    unmatched = json.loads((tmp_path / ".shipwright/adopt/intent-questions.json").read_text(encoding="utf-8"))["unmatched"]
    assert unmatched == plan.warnings


def test_an_unreadable_existing_intent_md_is_left_alone(tmp_path: Path) -> None:
    (tmp_path / ".shipwright" / "planning").mkdir(parents=True)
    (tmp_path / INTENT_REL).write_text("not an intent file", encoding="utf-8")
    feats = _features()
    plan = plan_intent(tmp_path, "X", BLOCK, feats)
    assert plan.status == "unreadable_existing" and plan.doc is None
    assert all("capability" not in f for f in feats)
    assert (tmp_path / INTENT_REL).read_text(encoding="utf-8") == "not an intent file"
    assert finish_intent(tmp_path, plan)["status"] == "unreadable_existing"


def test_every_element_gets_one_plain_question_with_the_registry_labels(tmp_path: Path) -> None:
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, _features())
    qs = questions_for(plan.doc)
    assert [q["element"] for q in qs] == ["INT-01", "NG-01", "CAP-01", "CAP-02", "SCN-01", "SCN-02"]
    assert all(q["options"] == list(OPTIONS) and ("meant to be like this" in q["question"] or "stay that way" in q["question"]) for q in qs)
    labels = {}
    exec((REPO_ROOT / "shared/scripts/lib/intent_labels.py").read_text(encoding="utf-8"), labels)
    assert [labels["LABELS"][o] for o in OPTIONS] == ["accept", "edit", "reject"]
    assert not any(tok in q["question"] for q in qs for tok in ("CAP-", "SCN-", "FR-"))


def test_derived_catalogue_counts_the_elements_and_still_reads_closed(tmp_path: Path) -> None:
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, _features())
    _catalogue(tmp_path)
    finish_intent(tmp_path, plan)
    doc = json.loads((tmp_path / ".shipwright/adopt/derived-catalogue.json").read_text(encoding="utf-8"))
    assert doc["intent"]["confirmed"] == 0 and doc["intent"]["assumption"] == 6
    assert "not what is wanted" in doc["intent"]["caveat"]
    assert read_summary(tmp_path).total == 4


@pytest.mark.parametrize("mutate,needle", [
    (lambda b: b.pop("intent"), "`intent` is required"),
    (lambda b: b.update(extra=[]), "unknown key"),
    (lambda b: b["intent"].append("See `code` here."), "not plain text"),
    (lambda b: b["non_goals"].append("Not FR-01.01 at all."), "names an id"),
    (lambda b: b["capabilities"][0].update(name="Browse"), "repeats another capability"),
    (lambda b: b["capabilities"][0].update(name="Order: now"), "must not contain ':'"),
    (lambda b: b["scenarios"][0].update(routes=[]), "must not be empty"),
    (lambda b: b["capabilities"][0].update(routes=[]), "must not be empty"),
    (lambda b: b["scenarios"][1].update(text="A customer finds a bouquet and orders it."), "repeats another scenario"),
    (lambda b: b["capabilities"][0].update(text="Pays [assumption]"), "not plain text"),
    (lambda b: b["scenarios"].append("just a string"), "must be an object"),
])
def test_a_malformed_block_fails_loud_and_names_the_element(mutate, needle) -> None:
    block = json.loads(json.dumps(BLOCK))
    mutate(block)
    with pytest.raises(ValueError, match=needle):
        validate_intent_block(block)


def test_the_enrichment_schema_wraps_the_block_error() -> None:
    data = {"product_description": "p", "features": [], "architecture_prose": "a",
            "architecture_diagram": "d", "conventions_prose": "c", "adrs": [], "intent": {"intent": []}}
    with pytest.raises(EnrichmentValidationError, match="'intent'"):
        validate_enrichment(data)
    data["intent"] = BLOCK
    validate_enrichment(data)


def test_loading_the_shared_parser_leaves_adopts_own_lib_in_place(monkeypatch: pytest.MonkeyPatch) -> None:
    import lib.spec_table as before
    own_lib, path_before = sys.modules["lib"], list(sys.path)
    monkeypatch.delitem(sys.modules, "_shipwright_adopt_intent_parser", raising=False)   # force the real swap path, not the cache
    parser = shared_intent_parser()
    import lib.spec_table as after
    assert before is after and sys.modules["lib"] is own_lib and sys.path == path_before
    assert "lib.intent_parser" not in sys.modules and "lib.intent_markup" not in sys.modules
    assert parser.parse_intent("---\nintent_version: 1\nproduct: X\n---\n")["product"] == "X"


def test_quality_requirement_rows_count_as_unassigned_and_a_stale_questions_file_goes(tmp_path: Path) -> None:
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, _features())
    assert finish_intent(tmp_path, plan, quality_rows=2)["unassigned_frs"] == 3
    questions = tmp_path / ".shipwright/adopt/intent-questions.json"
    assert questions.is_file()
    finish_intent(tmp_path, plan_intent(tmp_path, "Flower Shop", None, _features()))
    assert not questions.exists()


def test_two_features_on_one_route_both_get_the_capability(tmp_path: Path) -> None:
    feats = [{"fr_id": "FR-01.01", "route": "/orders", "method": "GET"}, {"fr_id": "FR-01.02", "route": "/orders/", "method": "POST"}]
    block = json.loads(json.dumps(BLOCK))
    block["capabilities"] = [block["capabilities"][0]]
    block["scenarios"] = [{"text": "A customer orders.", "routes": ["/orders"]}]
    plan = plan_intent(tmp_path, "Flower Shop", block, feats)
    assert [f["capability"] for f in feats] == ["CAP-01", "CAP-01"] and plan.paths == [("SCN-01", ["FR-01.01", "FR-01.02"])]


def test_an_intent_md_that_appears_during_the_run_is_never_overwritten(tmp_path: Path) -> None:
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, _features())
    (tmp_path / ".shipwright" / "planning").mkdir(parents=True)
    (tmp_path / INTENT_REL).write_text("someone else wrote this", encoding="utf-8")
    report = finish_intent(tmp_path, plan)
    assert (tmp_path / INTENT_REL).read_text(encoding="utf-8") == "someone else wrote this"
    assert report["status"] == "preserved_existing" and "path" not in report


def test_a_re_adopt_without_a_block_warns_that_the_spec_loses_its_links(tmp_path: Path) -> None:
    (tmp_path / ".shipwright" / "planning").mkdir(parents=True)
    (tmp_path / INTENT_REL).write_text("x", encoding="utf-8")
    plan = plan_intent(tmp_path, "X", None, _features())
    assert any("regenerated spec.md has no Capability column" in w for w in plan.warnings)


def test_a_capability_on_no_scenario_path_is_warned_about(tmp_path: Path) -> None:
    block = json.loads(json.dumps(BLOCK))
    block["scenarios"] = [block["scenarios"][1]]          # only "/" is walked: Order has none
    plan = plan_intent(tmp_path, "Flower Shop", block, _features())
    assert any("'Order' is on no scenario path" in w for w in plan.warnings)


def test_the_shared_parser_has_only_top_level_lib_imports() -> None:
    """shared_intent_parser restores adopt's own lib after the import, so a deferred `import lib.x` would bind the wrong package."""
    source = (REPO_ROOT / "shared/scripts/lib/intent_parser.py").read_text(encoding="utf-8")
    deferred = [ln for ln in source.splitlines() if ln.startswith((" ", "\t")) and ("import lib" in ln or "from lib" in ln)]
    assert deferred == []


def test_features_without_a_capability_are_counted_and_warned_about(tmp_path: Path) -> None:
    plan = plan_intent(tmp_path, "Flower Shop", BLOCK, _features())
    assert plan.unassigned == 1 and any("name no capability" in w for w in plan.warnings)
    assert finish_intent(tmp_path, plan)["unassigned_frs"] == 1
