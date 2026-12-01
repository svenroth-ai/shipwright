"""U2a2: the Stand line, the read page, the capability map and their command-line tool (in process, no subprocess, no git)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended: shared/tests/tools must not shadow scripts/tools)
from _intent_question_helpers import SAMPLE, load_cli, make_doc, project, records_for  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_page import load_context, render_detail, render_page
from lib.intent_parser import parse_intent
from lib.intent_question import group_questions
from lib.intent_stand import stand_line

pytestmark = pytest.mark.covers("FR-01.16")  # the intent.md format and its confirmation flow; no AC is claimed

render_cli = load_cli("intent_render")


def test_page_and_question_carry_the_same_digest_and_the_page_greys_the_fr_mapping(tmp_path):
    root = project(tmp_path)
    doc = parse_intent(SAMPLE)
    stand = stand_line(doc, root)
    page = render_page(doc, stand, load_context(root))
    assert stand in page.split("\n") and stand.endswith(ic.short_digest(doc))
    (q,) = group_questions(doc, stand, "intent")
    assert q["question"].endswith(stand) and stand in q["options"][0]["preview"].split("\n")
    assert '<span style="color:#888">FRs (information): FR-01.01, FR-01.02</span>' in page
    assert "**CAP-02 Pantry search**" in page and "_(assumption)_" in page


def test_stand_number_is_stable_across_recording_and_moves_on_a_changed_file(tmp_path):
    root = project(tmp_path)
    doc = parse_intent(SAMPLE)
    assert stand_line(doc, root).startswith("Stand v1 ·")
    (q,) = group_questions(doc, stand_line(doc, root), "intent")
    (rec,) = records_for([q], SAMPLE, {q["question"]: "Accept"})
    ic.append_records(root, "s1", "u1", [rec])
    assert stand_line(doc, root).startswith("Stand v1 ·")            # same digest, same number once it is recorded
    changed = parse_intent(SAMPLE.replace("Find a recipe", "Look up a recipe"))
    assert stand_line(changed, root).startswith("Stand v2 ·")


def test_map_has_one_block_per_cap_one_line_per_fr_and_no_ac_text_and_is_byte_identical(tmp_path):
    root = project(tmp_path)
    first, second = render_cli.render(root, True), render_cli.render(root, True)
    assert first == second and render_cli.render(root, False) == render_cli.render(root, False)
    assert [ln for ln in first.split("\n") if ln.startswith("## ")] == [
        "## CAP-01 Collection", "## CAP-02 Pantry search", "## Not assigned to a capability", "## Scenarios without a path"]
    fr_lines = [ln for ln in first.split("\n") if ln.startswith("- FR-")]
    assert [ln.split(" ")[1] for ln in fr_lines] == ["FR-01.01", "FR-01.02", "FR-01.03", "FR-01.04", "FR-01.05"]
    assert "- FR-01.01 Save a recipe — 3 tests (e2e 1, unit 2)" in fr_lines
    assert "SECRET-AC-TEXT" not in first and "Nobody owns" not in first
    assert "Scenarios: SCN-01 A cook pastes a recipe" in first and "(names CAP-09, which intent.md does not have)" in first
    assert "## Scenarios without a path" in first and "SCN-02" in first.split("## Scenarios without a path")[1]


def test_map_without_traceability_says_so_and_a_missing_intent_is_one_line(tmp_path):
    root = project(tmp_path)
    (root / ".shipwright" / "compliance" / "test-traceability.json").unlink()
    text = render_detail(parse_intent(SAMPLE), "Stand v1 · abcdef", load_context(root))
    assert "test counts are left out" in text and "tests" not in "".join(ln for ln in text.split("\n") if ln.startswith("- FR-"))
    empty = tmp_path / "none"
    empty.mkdir()
    assert render_cli.render(empty, False).startswith("No intent declared")


def test_a_traceability_file_whose_requirements_are_not_an_object_counts_as_missing(tmp_path):
    root = project(tmp_path)
    (root / ".shipwright" / "compliance" / "test-traceability.json").write_text('{"requirements": []}', encoding="utf-8")
    assert load_context(root).tests is None


def test_render_cli_writes_lf_bytes_and_refuses_an_unparseable_file(tmp_path, capsys):
    root = project(tmp_path)
    target = tmp_path / "page.md"
    assert render_cli.main(["--project-root", str(root), "--detail", "--out", str(target)]) == 0
    assert target.read_bytes() == render_cli.render(root, True).encode("utf-8") and b"\r" not in target.read_bytes()
    (root / ".shipwright" / "planning" / "intent.md").write_text("not an intent file", encoding="utf-8")
    assert render_cli.main(["--project-root", str(root)]) == 1 and "intent_render:" in capsys.readouterr().err


def test_page_escapes_markup_and_markdown_in_element_text_and_names():
    doc = make_doc(caps=["Do <b>x</b> & y."])
    assert "&lt;b&gt;x&lt;/b&gt; &amp; y." in render_page(doc, "Stand v1 · abcdef", None)
    doc = make_doc(caps=["Use ~~x~~, *y*, _z_, [a](b), **c** and `d`, back\\slash."])
    doc["capabilities"][0]["name"] = "Cap_*1*"
    page = render_page(doc, "Stand v1 · abcdef", None)
    for literal in ("\\~\\~x\\~\\~", "\\*y\\*", "\\_z\\_", "\\[a\\](b)", "\\*\\*c\\*\\*", "\\`d\\`", "back\\\\slash", "Cap\\_\\*1\\*"):
        assert literal in page, literal


def test_status_scenario_path_cells_and_fr_tokens_are_escaped(tmp_path):
    root = project(tmp_path)
    spec = root / ".shipwright" / "planning" / "01-demo" / "spec.md"
    spec.write_text(spec.read_text(encoding="utf-8") + "| SCN-77<i> | FR-01.03<b>, FR-01.04 |\n", encoding="utf-8", newline="\n")
    doc = make_doc(caps=["Do it."])
    doc["capabilities"][0]["status"] = "<u>x</u>"
    assert "_(&lt;u&gt;x&lt;/u&gt;)_" in render_page(doc, "Stand v1 · abcdef", None)
    out = render_detail(parse_intent(SAMPLE), "Stand v1 · abcdef", load_context(root))
    assert "SCN-77&lt;i&gt; (path FR-01.03&lt;b&gt;, FR-01.04)" in out and "<i>" not in out and "<b>" not in out


def test_map_marks_an_unnamed_fr_lists_an_unknown_scenario_path_and_escapes_everything(tmp_path):
    root = project(tmp_path)
    spec = root / ".shipwright" / "planning" / "01-demo" / "spec.md"
    text = spec.read_text(encoding="utf-8").replace("| Save a recipe |", "|  |").replace("List recipes", "List <i>recipes</i>")
    spec.write_text(text + "| SCN-77 | FR-01.03 |\n", encoding="utf-8", newline="\n")
    doc = parse_intent(SAMPLE)
    out = render_detail(doc, "Stand v1 · abcdef", load_context(root))
    assert "- FR-01.01 (no name)" in out and "SECRET-AC-TEXT" not in out
    assert "List &lt;i&gt;recipes&lt;/i&gt;" in out
    assert "## Scenario paths naming a scenario intent.md does not have" in out and "SCN-77 (path FR-01.03)" in out
    assert "(path FR-01.01, FR-01.02)" in out

