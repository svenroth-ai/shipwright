"""U4: what the project phase writes and reads of intent.md: the draft writer, the confirm step, the summary and the intent-first check.

In process (no subprocess, no git). The records are written by the real hook through the shared fixture, so ``confirm`` is
tested against what the hook really produces, never against a record this file made up.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended: shared/tests/tools must not shadow scripts/tools)
from _intent_question_helpers import load_cli  # noqa: E402

from lib import intent_confirmation as ic
from lib import intent_draft as write_draft
from lib.intent_draft import build_doc, confirm_doc, draft_text
from lib.intent_parser import parse_intent
from tools.verifiers.intent_first_check import check_intent_first
from shared.tests._intent_confirmation_fixtures import confirm, drops, verifier_only  # noqa: F401  (a fixture, used through usefixtures)

pytestmark = [pytest.mark.covers("FR-01.16"), pytest.mark.covers("FR-01.02/AC16"), pytest.mark.covers("FR-01.02/AC17"), pytest.mark.usefixtures("verifier_only")]   # the intent.md format and its flows; no AC is claimed

write_cli = load_cli("intent_write")
render_cli = load_cli("intent_render")

SPEC = {
    "product": "Recipe Box",
    "intent": ["Home cooks keep, find and share their own recipes in one place."],
    "non_goals": ["Not a meal-delivery service.", "Not a social network."],
    "capabilities": [{"name": "Collection", "text": "Keep recipes in a personal collection."},
                     {"name": "Pantry search", "text": "Find a recipe by what is in the pantry."}],
    "scenarios": ["A cook pastes a recipe and finds it in the collection.", "A cook lists three ingredients and opens a suggested recipe."],
}


def _spec_md(rows: list[tuple[str, str]], paths: list[tuple[str, str]]) -> str:
    head = "| ID | Area | Capability | Name | Priority | Description | Basis | Layers |\n|---|---|---|---|---|---|---|---|\n"
    body = "".join(f"| {fid} | A | {cap} | Thing {fid} | Must | The system SHALL work. | interview | unit |\n" for fid, cap in rows)
    table = "".join(f"| {scn} | {frs} |\n" for scn, frs in paths)
    return f"## 2. Functional Requirements\n\n{head}{body}\n## Scenario paths\n\n| SCN | FRs it passes |\n|---|---|\n{table}"


def project(tmp_path: Path, rows, paths, scope: str = "full_app", draft: bool = True) -> Path:
    (tmp_path / ".git").mkdir(parents=True)
    (tmp_path / ".shipwright" / "config").mkdir(parents=True)
    (tmp_path / ".shipwright" / "config" / "shipwright_project_config.json").write_text(json.dumps({"scope": scope}), encoding="utf-8")
    plan = tmp_path / ".shipwright" / "planning"
    (plan / "01-box").mkdir(parents=True)
    (plan / "01-box" / "spec.md").write_text(_spec_md(rows, paths), encoding="utf-8", newline="\n")
    if draft:
        (spec_file := tmp_path / "draft.json").write_text(json.dumps(SPEC), encoding="utf-8")
        assert write_cli.main(["draft", "--project-root", str(tmp_path), "--from-json", str(spec_file)]) == 0
    return tmp_path


GOOD_ROWS = [("FR-01.01", "CAP-01"), ("FR-01.02", "CAP-02")]
GOOD_PATHS = [("SCN-01", "FR-01.01"), ("SCN-02", "FR-01.02")]


def test_draft_assigns_ids_in_order_and_every_status_is_assumption_whatever_the_input_says():
    spec = {**SPEC, "intent": [{"text": "x " * 3, "status": "confirmed"}], "capabilities": [{"name": "A", "text": "B.", "status": "confirmed"}]}
    doc = build_doc(spec)
    assert [e["id"] for e in doc["non_goals"]] == ["NG-01", "NG-02"] and doc["capabilities"][0]["id"] == "CAP-01"
    assert {e["status"] for k in ("intent", "non_goals", "capabilities", "scenarios") for e in doc[k]} == {"assumption"}
    assert parse_intent(draft_text(SPEC, None))["capabilities"][1]["name"] == "Pantry search"


@pytest.mark.parametrize("bad", [{"product": ""}, {**SPEC, "capabilities": []}, {**SPEC, "scenarios": []},
                                 {**SPEC, "capabilities": [{"text": "no name"}]}, {**SPEC, "non_goals": "a string"}])
def test_draft_refuses_input_that_would_not_make_an_intent(bad):
    with pytest.raises(ValueError):
        build_doc(bad)


def test_draft_does_not_overwrite_a_file_with_a_confirmed_element_but_rewrites_assumptions(tmp_path):
    first = draft_text(SPEC, None)
    assert draft_text({**SPEC, "intent": ["Another purpose."]}, first)       # only assumptions: free to reword
    with pytest.raises(ValueError, match="confirmed"):
        draft_text(SPEC, first.replace("[assumption]", "[confirmed]", 1))


def test_confirm_flips_only_what_the_hook_recorded_and_only_for_the_current_text(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    path = root / ic.INTENT_REL
    text = path.read_text(encoding="utf-8")
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0 and path.read_text(encoding="utf-8") == text   # no record: nothing flips
    confirm(root, text, ids=("INT-01", "CAP-01"), header="Intent: CAPs")
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0
    doc = parse_intent(path.read_text(encoding="utf-8"))
    assert doc["intent"][0]["status"] == "confirmed" and doc["capabilities"][0]["status"] == "confirmed"
    assert doc["capabilities"][1]["status"] == "assumption" and doc["scenarios"][0]["status"] == "assumption"
    edited = path.read_text(encoding="utf-8").replace("Keep recipes in a personal collection.", "Keep and tag recipes.").replace("CAP-01 Collection: Keep and tag recipes. [confirmed]", "CAP-01 Collection: Keep and tag recipes. [assumption]")
    path.write_text(edited, encoding="utf-8")
    new_text, report = confirm_doc(edited, drops(root))
    assert report["left_assumption"].count("CAP-01") == 1 and "CAP-01" not in report["confirmed"]       # text changed after the record
    assert parse_intent(new_text)["capabilities"][0]["status"] == "assumption"


def test_confirm_drops_a_non_goal_the_person_unticked_and_confirms_the_ticked_one(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    text = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    confirm(root, text, ids=("NG-01", "NG-02"), multi=True, options=("NG-01 delivery", "NG-02 social"), answer="NG-01 delivery", header="Intent: NGs")
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    assert [(e["id"], e["status"]) for e in doc["non_goals"]] == [("NG-01", "confirmed")]


def test_confirm_refuses_a_missing_file_and_writes_no_records(tmp_path, capsys):
    assert write_cli.main(["confirm", "--project-root", str(tmp_path)]) == 1 and "does not exist" in capsys.readouterr().err
    assert drops(tmp_path) == {}


def test_summary_has_one_line_per_capability_writes_the_page_and_names_it_as_the_link(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    first = render_cli.render(root, False, True)
    lines = first.splitlines()
    assert lines[0].startswith("Intent of Recipe Box: 2 capabilities, 2 key scenarios, 2 non-goals")
    assert [ln.split(" ")[1] for ln in lines if ln.startswith("- CAP-")] == ["CAP-01", "CAP-02"] and "requirement" not in lines[1]
    page = root / ".shipwright" / "runtime" / "intent-page.md"
    assert lines[-1] == f"Read the page: {page.resolve()}" and page.is_file() and "**CAP-01 Collection**" in page.read_text(encoding="utf-8")
    assert "assumption" in lines[-2] and first == render_cli.render(root, False, True)       # byte-identical over two runs


def test_summary_without_an_intent_is_one_line(tmp_path):
    assert render_cli.render(tmp_path, False, True).startswith("No intent declared")


def test_intent_first_is_green_for_a_linked_intent_and_not_applicable_where_it_does_not_apply(tmp_path):
    ok = check_intent_first(project(tmp_path / "a", GOOD_ROWS, GOOD_PATHS))
    assert ok.ok is True and "2 capabilities, 2 scenarios, 2 requirements, all linked" in ok.detail
    assert check_intent_first(project(tmp_path / "b", GOOD_ROWS, GOOD_PATHS, scope="extension", draft=False)).detail.startswith("not applicable")
    empty = tmp_path / "c"
    (empty / ".shipwright" / "config").mkdir(parents=True)
    (empty / ".shipwright" / "config" / "shipwright_project_config.json").write_text('{"scope": "full_app"}', encoding="utf-8")
    assert check_intent_first(empty).detail == "not applicable: no requirements written yet"


@pytest.mark.parametrize("rows, paths, draft, expect", [
    (GOOD_ROWS, GOOD_PATHS, False, "is missing but 2 requirements exist"),
    ([("FR-01.01", "CAP-01"), ("FR-01.02", "CAP-09")], GOOD_PATHS, True, "naming no existing capability: FR-01.02"),
    ([("FR-01.01", "CAP-01"), ("FR-01.02", "")], GOOD_PATHS, True, "naming no existing capability: FR-01.02"),
    ([("FR-01.01", "CAP-01"), ("FR-01.02", "CAP-01")], GOOD_PATHS, True, "capability(ies) without a requirement: CAP-02"),
    (GOOD_ROWS, [("SCN-01", "FR-01.01")], True, "capability(ies) without a scenario path: CAP-02"),
])
def test_intent_first_names_each_seeded_gap_as_a_warning_never_an_error(tmp_path, rows, paths, draft, expect):
    res = check_intent_first(project(tmp_path, rows, paths, draft=draft))
    assert res.ok is False and res.severity == "warning" and expect in res.detail


def test_intent_first_reports_an_unparseable_intent(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    (root / ic.INTENT_REL).write_text("not an intent file", encoding="utf-8")
    assert "does not parse" in check_intent_first(root).detail


def test_ready_is_the_guard_before_the_first_requirement_and_a_resumed_session_cannot_go_around_it(tmp_path, capsys):
    """Step 6 runs ``ready`` first: no file, an unparseable file, or no capability / scenario is exit 1 with the reason."""
    assert write_cli.main(["ready", "--project-root", str(tmp_path)]) == 1 and "does not exist" in capsys.readouterr().err
    root = project(tmp_path / "p", GOOD_ROWS, GOOD_PATHS)
    capsys.readouterr()
    assert write_cli.main(["ready", "--project-root", str(root)]) == 0
    assert json.loads(capsys.readouterr().out) == {"ready": True, "capabilities": ["CAP-01 Collection", "CAP-02 Pantry search"], "scenarios": ["SCN-01", "SCN-02"]}
    (root / ic.INTENT_REL).write_text("not an intent file", encoding="utf-8")
    assert write_cli.main(["ready", "--project-root", str(root)]) == 1 and "front matter" in capsys.readouterr().err
    half = draft_text({**SPEC, "scenarios": ["x."]}, None).split("## Key scenarios")[0]
    (root / ic.INTENT_REL).write_text(half, encoding="utf-8")
    assert write_cli.main(["ready", "--project-root", str(root)]) == 1 and "no key scenario" in capsys.readouterr().err


def test_a_rerun_of_the_phase_cannot_clobber_a_confirmed_intent_and_leaves_the_file_untouched(tmp_path, capsys):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    text = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    confirm(root, text, ids=("INT-01", "CAP-01"), header="Intent: CAPs")
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0
    before = (root / ic.INTENT_REL).read_bytes()
    capsys.readouterr()
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 1
    assert "confirmed" in capsys.readouterr().err and (root / ic.INTENT_REL).read_bytes() == before


def test_the_page_and_summary_follow_an_edit_between_the_dialogs_and_the_edit_needs_a_fresh_accept(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    first = render_cli.render(root, False, True)
    confirm(root, (root / ic.INTENT_REL).read_text(encoding="utf-8"), ids=("CAP-01",), header="Intent: CAPs")
    (spec_file := root / "draft.json").write_text(json.dumps({**SPEC, "capabilities": [{"name": "Collection", "text": "Keep and tag recipes."}, SPEC["capabilities"][1]]}), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(spec_file)]) == 0     # only assumptions so far: free to reword
    second = render_cli.render(root, False, True)
    assert "Keep and tag recipes." in second and second != first and "Keep and tag recipes." in (root / ".shipwright/runtime/intent-page.md").read_text(encoding="utf-8")
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0
    assert parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))["capabilities"][0]["status"] == "assumption"   # the old record is for the old text


def test_the_old_seven_column_header_without_an_intent_gets_the_one_warning_not_an_error(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS, draft=False)
    spec = root / ".shipwright" / "planning" / "01-box" / "spec.md"
    spec.write_text(spec.read_text(encoding="utf-8").replace("| Capability ", "").replace("| CAP-01 ", "").replace("| CAP-02 ", "").replace("---|---|---|---|---|---|---|---|", "---|---|---|---|---|---|---|"), encoding="utf-8")
    res = check_intent_first(root)
    assert res.ok is False and res.severity == "warning" and "is missing" in res.detail


def test_draft_never_overwrites_an_unreadable_file_that_still_shows_a_confirmed_status():
    broken = "---\nintent_version: 1\nproduct: X\n---\n\n## Capabilities\n\n- CAP-01 A: fine. [confirmed]\nstray line\n"
    with pytest.raises(ValueError, match="does not parse"):
        draft_text(SPEC, broken)
    assert draft_text(SPEC, "  ")        # nothing of the person's to lose


def test_an_untick_record_about_older_text_drops_nothing(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    text = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    confirm(root, text, ids=("NG-01", "NG-02"), multi=True, options=("NG-01 delivery", "NG-02 social"), answer="NG-01 delivery", header="Intent: NGs")
    reworded = {**SPEC, "non_goals": [SPEC["non_goals"][0], "Not a chat product."]}
    (root / "draft.json").write_text(json.dumps(reworded), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    assert [(e["id"], e["status"]) for e in doc["non_goals"]] == [("NG-01", "confirmed"), ("NG-02", "assumption")]      # the new NG-02 is asked again


def test_the_summary_before_any_requirement_shows_no_zero_counts(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    (root / ".shipwright" / "planning" / "01-box" / "spec.md").unlink()
    assert "requirement" not in render_cli.render(root, False, True).split("Read the page")[0].split("\n", 1)[1]


def test_a_draft_without_a_purpose_is_refused(tmp_path):
    with pytest.raises(ValueError, match="intent"):
        draft_text({**SPEC, "intent": []}, None)


def test_a_scenario_path_naming_an_unknown_scenario_is_reported(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    spec = root / ".shipwright" / "planning" / "01-box" / "spec.md"
    spec.write_text(spec.read_text(encoding="utf-8").rstrip("\n") + "\n| SCN-09 | FR-01.01 |\n", encoding="utf-8")
    assert "SCN-09" in check_intent_first(root).detail


def test_a_redraft_keeps_the_ids_of_unchanged_elements_and_never_renumbers_them(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    caps = [SPEC["capabilities"][0], {"name": "Sharing", "text": "Share a recipe by link."}, SPEC["capabilities"][1]]
    (root / "draft.json").write_text(json.dumps({**SPEC, "capabilities": caps}), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    assert {c["name"]: c["id"] for c in doc["capabilities"]} == {"Collection": "CAP-01", "Sharing": "CAP-03", "Pantry search": "CAP-02"}


def test_a_draft_never_overwrites_an_unreadable_non_empty_file_in_any_spelling(tmp_path):
    for broken in ("garbage", "---\nintent_version: 1\nproduct: X\n---\n- CAP-01 A: t. [Confirmed]\n"):
        with pytest.raises(ValueError, match="does not parse"):
            draft_text(SPEC, broken)


def test_an_other_only_answer_never_drops_a_non_goal_and_a_confirmed_one_is_never_dropped(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    files = {"x.jsonl": ""}
    assert write_draft._unticked(doc, files) == []
    doc["non_goals"][0]["status"] = "confirmed"
    assert write_draft._unticked(doc, files) == []


def test_the_confirm_report_names_what_f11_would_still_red(tmp_path, capsys):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    capsys.readouterr()
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0
    assert json.loads(capsys.readouterr().out)["unresolved"] == []


def test_the_intent_first_warning_is_exempt_from_strict_so_an_upgrade_never_reds_it(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS, draft=False)
    res = check_intent_first(root)
    assert res.ok is False and res.strict_exempt is True
