"""U2c: change level, the "what changed for you" block, and the F11 rule for changed confirmed elements.

In-process and stdlib-only (test cost: about 20 cases, well under a second): documents are dicts, projects live in
``tmp_path``, git is a fake, the recorder writes the records. No subprocess.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended, never shadowing scripts/tools)
from _intent_question_helpers import SAMPLE, load_cli, make_doc, project  # noqa: E402

from lib import intent_change_level as lvl
from lib.intent_parser import parse_intent
from lib.intent_what_changed import MAX_LINES, build_block, load_fr_index

pytestmark = pytest.mark.covers("FR-01.11/AC70")  # the confirmation check and the closing summary join the one set of finishing checks

cli = load_cli("intent_change_report")
NONE_EVENT = {"spec_impact": "none", "spec_impact_justification": "docs only"}


def _doc(*, caps=("Take a description to a deployed app.",), ngs=("Not a hosting provider.",), status="assumption"):
    doc = make_doc(caps=caps, ngs=ngs)
    for key in ("intent", "non_goals", "capabilities", "scenarios"):
        for el in doc[key]:
            el["status"] = status
    return doc


# ------------------------------------------------------------------ level
def test_fixture_diffs_classify_each_level():
    base = _doc()
    assert lvl.classify(base, _doc())["level"] == "none"
    assert lvl.classify(base, _doc(), spec_touched=True)["level"] == "fr_ac"
    assert lvl.classify(base, _doc(), fr_ids=("FR-01.01",))["level"] == "fr_ac"
    reworded = _doc(caps=("Take a description to a running app.",))
    res = lvl.classify(base, reworded, spec_touched=True)
    assert (res["level"], res["needs_question"], res["removed"]) == ("cap_scn", ["CAP-01"], [])
    added = _doc(caps=("Take a description to a deployed app.", "Keep recipes."))
    assert lvl.classify(base, added)["level"] == "cap_scn" and lvl.classify(base, added)["elements"][0]["change"] == "added"
    res = lvl.classify(base, _doc(ngs=()), spec_touched=True)
    assert (res["level"], res["removed"], res["needs_question"]) == ("intent", ["NG-01"], [])


def test_the_highest_level_wins_and_a_status_flip_is_no_change():
    new = _doc(caps=("Changed capability text.",), ngs=("Not a hosting company.",))
    assert lvl.classify(_doc(), new)["level"] == "intent"
    assert lvl.classify(_doc(), _doc(status="confirmed"))["level"] == "none"       # same text: not a change of the element


def test_without_intent_md_the_answer_is_not_applicable_and_never_an_error():
    res = lvl.classify(None, None)
    assert (res["level"], res["intent_md"], res["elements"]) == ("none", "not applicable (no intent declared)", [])
    assert lvl.classify(None, None, spec_touched=True)["level"] == "fr_ac"
    first = lvl.classify(None, _doc())                      # the file appears: every element is new
    assert first["level"] == "intent" and first["intent_md"] == "applicable"


def test_a_product_spec_counts_an_iterate_spec_does_not():
    assert lvl.spec_changed([".shipwright/planning/01-x/spec.md"])
    assert lvl.spec_changed([".shipwright\\planning\\spec.md"])
    assert not lvl.spec_changed([".shipwright/planning/iterate/iterate-x/spec.md", "src/a.py"])


def _git_table(table):
    def fake(root, *argv):
        code, out = table.get(argv[0], (1, ""))
        return type("R", (), {"returncode": code, "stdout": out})()
    return fake


def test_old_ref_is_a_real_commit_and_a_missing_file_means_no_intent(tmp_path, monkeypatch):
    path = ".shipwright/planning/intent.md"
    monkeypatch.setattr(lvl, "_git", _git_table({"rev-parse": (0, "x"), "ls-tree": (0, path), "show": (0, SAMPLE)}))
    assert lvl.old_intent_from_ref(tmp_path, "good") == parse_intent(SAMPLE)
    with pytest.raises(ValueError):
        lvl.old_intent_from_ref(tmp_path, "--upload-pack=x")
    monkeypatch.setattr(lvl, "_git", _git_table({"rev-parse": (0, "x"), "ls-tree": (0, "")}))
    assert lvl.old_intent_from_ref(tmp_path, "good") is None
    for broken in ({"rev-parse": (1, "")}, {"rev-parse": (0, "x"), "ls-tree": (128, "")},
                   {"rev-parse": (0, "x"), "ls-tree": (0, path), "show": (128, "")}):
        monkeypatch.setattr(lvl, "_git", _git_table(broken))
        with pytest.raises(ValueError):
            lvl.old_intent_from_ref(tmp_path, "good")


def test_changed_paths_joins_tracked_and_untracked_and_refuses_a_git_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(lvl, "_git", _git_table({"diff": (0, "a.py\nb.md\n"), "ls-files": (0, "new/spec.md\n")}))
    assert lvl.changed_paths(tmp_path, "ref") == ["a.py", "b.md", "new/spec.md"]
    monkeypatch.setattr(lvl, "_git", _git_table({"diff": (128, ""), "ls-files": (0, "")}))
    with pytest.raises(ValueError):
        lvl.changed_paths(tmp_path, "ref")


# ------------------------------------------------------------------ the block
def test_spec_impact_none_prints_one_line():
    lines = build_block(NONE_EVENT, lvl.classify(_doc(), _doc()), {}, {"CAP-01": "Pipeline"})
    assert len(lines) == 1 and lines[0].startswith("What changed for you: nothing") and "docs only" in lines[0]
    assert len(build_block({"spec_impact": "none"}, lvl.classify(None, None), {}, None)) == 1


def test_modify_prints_the_capability_and_one_sentence_per_fr(tmp_path):
    root = project(tmp_path)
    idx = load_fr_index(root)
    assert idx["FR-01.01"] == {"title": "Save a recipe", "cap": "CAP-01", "removed": False}
    event = {"spec_impact": "modify", "affected_frs": ["FR-01.01"], "new_frs": ["FR-01.02"]}
    lines = build_block(event, lvl.classify(None, None, fr_ids=("FR-01.01", "FR-01.02")), idx, {"CAP-01": "Collection"})
    assert lines[0] == "What changed for you (capability CAP-01 Collection):"
    assert "- FR-01.02 List recipes: added." in lines and "- FR-01.01 Save a recipe: changed." in lines
    assert "SECRET-AC-TEXT" not in "\n".join(lines) and len(lines) <= MAX_LINES


def test_a_removed_fr_and_an_unknown_fr_are_said_plainly():
    idx = {"FR-9.1": {"title": "Old thing", "cap": None, "removed": True}}
    lines = build_block({"affected_frs": ["FR-9.1", "FR-9.2"]}, lvl.classify(None, None, fr_ids=("FR-9.1",)), idx, {})
    assert lines[0].endswith("no capability assigned):")
    assert "- FR-9.1 Old thing: removed." in lines and "- FR-9.2 (title not found): changed." in lines


def test_a_cap_or_scn_change_prints_the_link_and_needs_your_confirmation():
    old, new = _doc(), _doc(caps=("Take a description to a running app.",))
    lines = build_block({"spec_impact": "none"}, lvl.classify(old, new), {}, {"CAP-01": "Cap1"}, "https://x.example/page")
    assert lines[-1] == "Needs your confirmation: CAP-01 (page: https://x.example/page)."
    assert "CAP-01 Cap1" in lines[0]
    no_link = build_block({"spec_impact": "none"}, lvl.classify(old, new), {}, {}, None)
    assert "needs your confirmation" in no_link[-1].lower() and "intent_render.py" in no_link[-1]


def test_many_frs_fold_into_three_lines_in_every_case():
    idx = {f"FR-1.{i:02d}": {"title": f"T{i}", "cap": "CAP-01", "removed": False} for i in range(1, 8)}
    event = {"affected_frs": list(idx)}
    plain = build_block(event, lvl.classify(None, None, fr_ids=tuple(idx)), idx, {})
    assert len(plain) == 3 and "more requirement" in plain[-1]
    with_link = build_block(event, lvl.classify(_doc(), _doc(caps=("Changed.",))), idx, {})
    assert len(with_link) == 3 and with_link[-1].startswith("Needs your confirmation") and "more requirement" in with_link[-2]


def test_without_intent_md_the_header_says_capabilities_are_not_applicable():
    idx = {"FR-1.01": {"title": "T", "cap": None, "removed": False}}
    lines = build_block({"affected_frs": ["FR-1.01"]}, lvl.classify(None, None, fr_ids=("FR-1.01",)), idx, None)
    assert "capabilities: not applicable, no intent declared" in lines[0]


# ------------------------------------------------------------------ the CLI (git faked)
def test_cli_level_and_block_without_intent_md_say_not_applicable(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "old_intent_from_ref", lambda root, ref: None)
    monkeypatch.setattr(cli, "changed_paths", lambda root, ref: [".shipwright/planning/01-demo/spec.md"])
    out = io.BytesIO()
    assert cli.main(["level", "--base-ref", "main", "--project-root", str(tmp_path)], out=out) == 0
    got = json.loads(out.getvalue())
    assert got["level"] == "fr_ac" and got["intent_md"].startswith("not applicable")
    ev = tmp_path / "ev.json"
    ev.write_text(json.dumps(NONE_EVENT), encoding="utf-8")
    out = io.BytesIO()
    assert cli.main(["block", "--base-ref", "main", "--event-json", str(ev), "--project-root", str(tmp_path)], out=out) == 0
    assert out.getvalue().decode().startswith("What changed for you: ")


def test_cli_block_on_a_project_with_a_changed_capability(tmp_path, monkeypatch):
    root = project(tmp_path)
    old = SAMPLE.replace("Keep recipes in a personal collection.", "Keep and share recipes.")
    monkeypatch.setattr(cli, "old_intent_from_ref", lambda r, ref: parse_intent(old))
    monkeypatch.setattr(cli, "changed_paths", lambda r, ref: [])
    ev = tmp_path / "ev.json"
    ev.write_text(json.dumps({"spec_impact": "modify", "affected_frs": ["FR-01.01"]}), encoding="utf-8")
    out = io.BytesIO()
    assert cli.main(["block", "--base-ref", "m", "--event-json", str(ev), "--page-link", "L", "--project-root", str(root)], out=out) == 0
    text = out.getvalue().decode()
    assert "FR-01.01 Save a recipe: changed." in text and "needs your confirmation" in text.lower() and "(page: L)" in text
    assert cli.main(["block", "--base-ref", "m", "--project-root", str(root)], out=io.BytesIO()) == 1       # no record, no block

    def bad(r, ref):
        raise ValueError("bad ref")
    monkeypatch.setattr(cli, "old_intent_from_ref", bad)
    assert cli.main(["level", "--base-ref", "m", "--project-root", str(root)], out=io.BytesIO()) == 1


def test_spec_impact_none_is_one_line_even_with_affected_frs_and_terminal_escapes_are_stripped():
    idx = {"FR-1.01": {"title": "T", "cap": None, "removed": False}}
    lines = build_block({"spec_impact": "none", "affected_frs": ["FR-1.01"], "spec_impact_justification": "tidy\x1b[31m up"}, lvl.classify(None, None), idx, {})
    assert len(lines) == 1 and "\x1b" not in lines[0]
    assert lvl.spec_changed(["plugins/x/tests/fixtures/spec.md"]) is False


def test_without_a_page_link_the_tool_renders_the_read_page_and_prints_its_path(tmp_path, monkeypatch):
    root = project(tmp_path)
    old = SAMPLE.replace("Keep recipes in a personal collection.", "Keep and share recipes.")
    monkeypatch.setattr(cli, "old_intent_from_ref", lambda r, ref: parse_intent(old))
    monkeypatch.setattr(cli, "changed_paths", lambda r, ref: [])
    ev = tmp_path / "ev.json"
    ev.write_text(json.dumps({"spec_impact": "none"}), encoding="utf-8")
    out = io.BytesIO()
    assert cli.main(["block", "--base-ref", "m", "--event-json", str(ev), "--project-root", str(root)], out=out) == 0
    page = root / cli.PAGE_RELPATH
    assert page.is_file() and str(page.resolve()) in out.getvalue().decode() and "CAP-01" in page.read_text(encoding="utf-8")


def test_a_demoted_confirmed_cap_renders_the_read_page_and_prints_its_path(tmp_path, monkeypatch):
    root = project(tmp_path, SAMPLE.replace("personal collection. [confirmed]", "personal collection. [assumption]"))
    monkeypatch.setattr(cli, "old_intent_from_ref", lambda r, ref: parse_intent(SAMPLE))
    monkeypatch.setattr(cli, "changed_paths", lambda r, ref: [])
    ev = tmp_path / "ev.json"
    ev.write_text(json.dumps({"spec_impact": "none"}), encoding="utf-8")
    out = io.BytesIO()
    assert cli.main(["block", "--base-ref", "m", "--event-json", str(ev), "--project-root", str(root)], out=out) == 0
    text = out.getvalue().decode()
    page = root / cli.PAGE_RELPATH
    assert "Needs your confirmation" in text and page.is_file() and str(page.resolve()) in text


def test_two_capabilities_in_one_cell_a_demotion_and_an_added_assumption():
    from lib.intent_what_changed import _CAP_ID
    assert _CAP_ID.search("CAP-01, CAP-02").group(0) == "CAP-01"
    added = lvl.classify(_doc(), _doc(caps=("Take a description to a deployed app.", "Keep recipes.")))
    assert added["level"] == "cap_scn" and added["needs_question"] == []
    assert build_block({"spec_impact": "none"}, added, {}, {})[0].endswith("nothing about what the product does.")
    demoted = lvl.classify(_doc(status="confirmed"), _doc())
    assert demoted["demoted"] and demoted["needs_question"] == [] and demoted["level"] == "intent"
    assert build_block({"spec_impact": "none"}, demoted, {}, {})[-1].startswith("Needs your confirmation")


def test_a_spec_change_with_a_none_record_says_so_and_a_string_event_field_is_ignored(tmp_path, monkeypatch):
    lines = build_block({"spec_impact": "none"}, lvl.classify(None, None, spec_touched=True), {}, None)
    assert len(lines) == 1 and "spec file changed" in lines[0]
    monkeypatch.setattr(cli, "old_intent_from_ref", lambda root, ref: None)
    monkeypatch.setattr(cli, "changed_paths", lambda root, ref: [])
    out = io.BytesIO()
    assert cli.main(["level", "--base-ref", "m", "--event-json", json.dumps({"affected_frs": "FR-01.01"}), "--project-root", str(tmp_path)], out=out) == 0
    assert json.loads(out.getvalue())["level"] == "none"
