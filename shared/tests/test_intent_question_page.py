"""U2a2: the question builder, the read page and the capability map of intent.md.

All in-process and stdlib-only: the builder output is fed to the U2a1 recorder's own verification
(``build_records``), the CLIs are driven through ``main(argv)``, and projects live in ``tmp_path``.
No subprocess, no git.
"""

from __future__ import annotations

import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

from lib import intent_confirmation as ic
from lib.intent_page import load_context, render_detail, render_page
from lib.intent_parser import format_intent, parse_intent
from lib.intent_question import PREVIEW_MAX_CHARS, diff_questions, group_questions, split_calls
from lib.intent_stand import stand_line

pytestmark = pytest.mark.covers("FR-01.16")  # the intent.md format and its confirmation flow; no AC is claimed

_TOOLS = Path(__file__).resolve().parents[1] / "scripts" / "tools"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_under_test", _TOOLS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod          # register before exec (the loader rule)
    spec.loader.exec_module(mod)
    return mod


question_cli, render_cli = _load("intent_confirm_question"), _load("intent_render")
SAMPLE = (Path(__file__).parent / "fixtures" / "intent" / "sample_intent.md").read_bytes().decode("utf-8").replace("\r\n", "\n")


def make_doc(caps=(), ngs=(), product="Demo") -> dict:
    doc = {"intent_version": 1, "product": product,
           "intent": [{"id": "INT-01", "text": "Ship software faster with control.", "status": "assumption"}],
           "non_goals": [{"id": f"NG-{i:02d}", "text": t, "status": "assumption"} for i, t in enumerate(ngs, 1)],
           "capabilities": [{"id": f"CAP-{i:02d}", "name": f"Cap{i}", "text": t, "status": "assumption"} for i, t in enumerate(caps, 1)],
           "scenarios": [{"id": "SCN-01", "text": "A person describes an app and gets it deployed.", "status": "assumption"}]}
    return doc


def records_for(questions: list[dict], text: str, answers: dict[str, str]) -> list[dict]:
    """The recorder's own verdict on a dialog: what the PostToolUse hook would write for these answers."""
    questions = json.loads(json.dumps(questions))       # the real round trip: the recorder compares previews by object identity
    return ic.build_records({"questions": questions}, {"answers": answers}, text, ts="t", session_id="s", tool_use_id="u", dwell_s=None)


def first_label(q: dict) -> str:
    return q["options"][0]["label"]


def all_questions(doc: dict) -> list[dict]:
    stand = "Stand v1 · " + ic.short_digest(doc)
    return [q for g in ("intent", "non_goals", "capabilities", "scenarios") if doc[g] or g == "intent"
            for q in group_questions(doc, stand, g)]


# ------------------------------------------------------------------ format_intent
def test_format_is_the_inverse_of_parse_for_canonical_text_and_for_documents():
    assert format_intent(parse_intent(SAMPLE)) == SAMPLE
    quoted = make_doc(caps=["Do a thing."], product='"Quoted" product "x"')
    assert parse_intent(format_intent(quoted)) == quoted
    assert format_intent(make_doc()).count("## ") == 2          # empty sections are left out


def test_format_refuses_a_document_the_parser_would_read_differently():
    bad = make_doc(caps=["two\nlines"])
    with pytest.raises(ValueError):
        format_intent(bad)


# ------------------------------------------------------------------ builder -> recorder contract
def test_builder_output_matches_the_file_byte_for_byte_and_the_recorder_verifies_every_question():
    doc = parse_intent(SAMPLE)
    questions = all_questions(doc)
    file_lines = {ln for ln in SAMPLE.split("\n") if ln.startswith("- ")}
    shown = {ln for q in questions for ln in (q.get("preview") or q["options"][0]["preview"]).split("\n") if ln.startswith("- ")}
    assert shown == file_lines
    for q in questions:
        labels = [o["label"] for o in q["options"]]
        answer = ", ".join(labels) if q["multiSelect"] else labels[0]
        (rec,) = records_for([q], SAMPLE, {q["question"]: answer})
        assert rec["verified"] is True, rec["verify_note"]
        assert rec["doc_digest"] == ic.doc_digest(doc)


def test_single_select_options_are_registry_labels_with_a_reject_and_no_recommendation():
    for q in all_questions(parse_intent(SAMPLE)):
        if not q["multiSelect"]:
            labels = [o["label"] for o in q["options"]]
            assert all(label in ic.LABELS for label in labels) and "reject" in {ic.LABELS[x] for x in labels}
            assert labels == ["Accept", "Reject"]                      # code orders them, accept first
    assert "recommend" not in json.dumps(all_questions(parse_intent(SAMPLE))).lower()


def test_seven_capabilities_fit_one_question_and_a_big_group_chunks_without_loss():
    seven = make_doc(caps=[("Capability sentence number %d, long enough to look real. " % i) * 5 for i in range(7)])
    assert len(group_questions(seven, "Stand v1 · abcdef", "capabilities")) == 1
    big = make_doc(caps=[("Sentence %02d of a very big product that does many things at once. " % i) * 4 for i in range(40)])
    text = format_intent(big)
    questions = all_questions(parse_intent(text))
    cap_qs = [q for q in questions if q["header"] == "Intent: CAPs"]
    assert len(cap_qs) > 1 and len({q["question"] for q in cap_qs}) == len(cap_qs)
    lines = [ln for q in cap_qs for ln in q["options"][0]["preview"].split("\n") if ln.startswith("- ")]
    assert lines == [ln for ln in text.split("\n") if ln.startswith("- CAP-")]          # all, in order, none cut
    assert all(len(q["options"][0]["preview"]) <= PREVIEW_MAX_CHARS for q in cap_qs)
    answers = {q["question"]: "Accept" for q in cap_qs}
    assert all(r["verified"] for r in records_for(cap_qs, text, answers))
    assert all(len(c["questions"]) <= 4 for c in split_calls(questions)) and len(split_calls(questions)) > 1


def test_one_element_over_the_limit_gets_its_own_question_uncut():
    doc = make_doc(caps=["x" * (PREVIEW_MAX_CHARS + 50), "short one."])
    qs = group_questions(doc, "Stand v1 · abcdef", "capabilities")
    assert len(qs) == 2 and "x" * (PREVIEW_MAX_CHARS + 50) in qs[0]["options"][0]["preview"]


def test_non_goals_are_picked_in_even_chunks_and_an_unticked_one_is_a_dropped_candidate():
    text = format_intent(make_doc(ngs=[f"Not goal number {i}." for i in range(1, 7)]))
    qs = [q for q in all_questions(parse_intent(text)) if q["multiSelect"]]
    assert [len(q["options"]) for q in qs] == [3, 3]
    picked = f"{qs[0]['options'][0]['label']}, {qs[0]['options'][2]['label']}"
    (rec,) = records_for([qs[0]], text, {qs[0]["question"]: picked})
    assert rec["verified"] and [e["selected"] for e in rec["elements"]] == [True, False, True]
    (none,) = records_for([qs[0]], text, {qs[0]["question"]: ""})            # ticking nothing is a valid answer: the rest dropped
    assert none["verified"] and not any(e["selected"] for e in none["elements"])


# ------------------------------------------------------------------ diff mode
def test_diff_question_shows_old_as_information_new_verbatim_and_verifies():
    old = parse_intent(SAMPLE)
    new_text = SAMPLE.replace("Keep recipes in a personal collection.", "Keep and tag recipes in a personal collection.")
    new = parse_intent(new_text)
    stand = "Stand v2 · " + ic.short_digest(new)
    (q,) = diff_questions(old, new, stand, ["CAP-01"], {"CAP-01": {"included": "tagging\nnow", "moves": "FR-01.02"}})
    preview = q["options"][0]["preview"]
    assert "OLD CAP-01 Collection: Keep recipes in a personal collection. [confirmed]" in preview
    assert "- CAP-01 Collection: Keep and tag recipes in a personal collection. [confirmed]" in preview.split("\n")
    assert "Newly included: tagging now" in preview and "FRs this moves: FR-01.02" in preview and "Newly excluded" not in preview
    assert [o["label"] for o in q["options"]] == ["Take the new version", "Keep the old one"]
    (rec,) = records_for([q], new_text, {q["question"]: "Take the new version"})
    assert rec["verified"] and rec["action"] == "accept"
    with pytest.raises(ValueError):
        diff_questions(old, new, stand, ["CAP-09"])
    (fresh,) = diff_questions(None, new, stand, ["CAP-02"])
    assert "no earlier text" in fresh["options"][0]["preview"]


# ------------------------------------------------------------------ stand line, page, map
def project(tmp_path: Path, intent_text: str = SAMPLE) -> Path:
    plan = tmp_path / ".shipwright" / "planning"
    (plan / "01-demo").mkdir(parents=True)
    (plan / "intent.md").write_text(intent_text, encoding="utf-8", newline="\n")
    (plan / "01-demo" / "spec.md").write_text(
        "## Functional Requirements\n\n"
        "| ID | Area | Capability | Name | Priority | Description | Basis | Layers |\n|---|---|---|---|---|---|---|---|\n"
        "| FR-01.01 | A | CAP-01 | Save a recipe | Must | SECRET-AC-TEXT: saves it. Then more. | code | unit |\n"
        "| FR-01.02 | A | CAP-01 | List recipes | Must | Lists them. | code | unit |\n"
        "| FR-01.03 | A | CAP-02 | Search by pantry | Must | Searches. | code | unit |\n"
        "| FR-01.04 | A |  | Orphan thing | Must | Nobody owns it. | code | unit |\n"
        "| FR-01.05 | A | CAP-09 | Ghost thing | Must | Names a missing capability. | code | unit |\n\n"
        "## Scenario paths\n\n| SCN | FRs it passes |\n|---|---|\n| SCN-01 | FR-01.01, FR-01.02 |\n", encoding="utf-8", newline="\n")
    (tmp_path / ".shipwright" / "compliance").mkdir(parents=True)
    (tmp_path / ".shipwright" / "compliance" / "test-traceability.json").write_text(json.dumps({"requirements": {
        "01::FR-01.01": {"id": "FR-01.01", "tests": {"unit": [{"id": "a"}, {"id": "b"}], "e2e": [{"id": "c"}]}}}}), encoding="utf-8")
    return tmp_path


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


# ------------------------------------------------------------------ the two CLIs, in process
def test_clis_run_through_main_with_lf_bytes_and_clear_refusals(tmp_path, capsys):
    root = project(tmp_path)
    out = io.BytesIO()
    assert question_cli.main(["all", "--project-root", str(root)], out=out) == 0
    payload = json.loads(out.getvalue().decode("utf-8"))
    assert len(payload["questions"]) == 4 and b"\r" not in out.getvalue()
    assert question_cli.main(["all", "--project-root", str(root), "--call", "2"], out=io.BytesIO()) == 1
    old = tmp_path / "old.md"
    old.write_text(SAMPLE.replace("personal collection", "private collection"), encoding="utf-8")
    assert question_cli.main(["--diff", "CAP-01", "--old-file", str(old), "--project-root", str(root)], out=out) == 0
    assert question_cli.main(["--diff", "CAP-01", "--project-root", str(root)], out=io.BytesIO()) == 1
    target = tmp_path / "page.md"
    assert render_cli.main(["--project-root", str(root), "--detail", "--out", str(target)]) == 0
    assert target.read_bytes() == render_cli.render(root, True).encode("utf-8")
    (root / ".shipwright" / "planning" / "intent.md").write_text("not an intent file", encoding="utf-8")
    assert render_cli.main(["--project-root", str(root)]) == 1 and "intent_render:" in capsys.readouterr().err


# ------------------------------------------------------------------ review-driven edges
@pytest.mark.parametrize("count, sizes", [(1, None), (2, [2]), (5, [3, 2]), (9, [3, 3, 3]), (13, [4, 3, 3, 3])])
def test_a_pick_list_never_has_a_single_option(count, sizes):
    text = format_intent(make_doc(ngs=[f"Not goal number {i}." for i in range(1, count + 1)]))
    qs = [q for q in all_questions(parse_intent(text)) if q["header"] == "Intent: NGs"]
    if sizes is None:         # a lone element is asked as Accept / Reject, still verifiable
        assert [o["label"] for o in qs[0]["options"]] == ["Accept", "Reject"] and not qs[0]["multiSelect"]
    else:
        assert [len(q["options"]) for q in qs] == sizes
    assert all(r["verified"] for q in qs for r in records_for([q], text, {q["question"]: q["options"][0]["label"]}))


def test_diff_refuses_an_unchanged_element_and_asks_a_repeated_id_once():
    doc = parse_intent(SAMPLE)
    with pytest.raises(ValueError):
        diff_questions(doc, doc, "Stand v1 · abcdef", ["CAP-01"])
    new = parse_intent(SAMPLE.replace("personal collection", "private collection"))
    assert len(diff_questions(doc, new, "Stand v2 · abcdef", ["CAP-01", "CAP-01"])) == 1


def _git_table(table):
    """A fake `_git`: (first word of the git command) -> (returncode, stdout)."""
    def fake(root, *argv):
        code, out = table.get(argv[0], (1, ""))
        return type("R", (), {"returncode": code, "stdout": out})()
    return fake


def test_old_ref_must_be_a_real_commit_and_only_a_missing_file_means_every_element_is_new(tmp_path, monkeypatch):
    path = ".shipwright/planning/intent.md"
    monkeypatch.setattr(question_cli, "_git", _git_table({"rev-parse": (0, "x"), "ls-tree": (0, path), "show": (0, SAMPLE)}))
    assert question_cli._old_from_ref(tmp_path, "goodref") == parse_intent(SAMPLE)
    for bad in ("--upload-pack=x",):
        with pytest.raises(ValueError):
            question_cli._old_from_ref(tmp_path, bad)
    monkeypatch.setattr(question_cli, "_git", _git_table({"rev-parse": (1, "")}))
    with pytest.raises(ValueError):                      # a mistyped ref is an error, never "no earlier text"
        question_cli._old_from_ref(tmp_path, "nope")
    monkeypatch.setattr(question_cli, "_git", _git_table({"rev-parse": (0, "x"), "ls-tree": (0, "")}))
    assert question_cli._old_from_ref(tmp_path, "goodref") is None        # real commit, file not there: all new
    for broken in ({"rev-parse": (0, "x"), "ls-tree": (128, "")}, {"rev-parse": (0, "x"), "ls-tree": (0, path), "show": (128, "")}):
        monkeypatch.setattr(question_cli, "_git", _git_table(broken))
        with pytest.raises(ValueError):
            question_cli._old_from_ref(tmp_path, "goodref")



def test_only_non_goals_can_be_a_pick_list_and_a_malformed_info_file_is_refused(tmp_path, capsys):
    root = project(tmp_path)
    with pytest.raises(ValueError):
        group_questions(parse_intent(SAMPLE), "Stand v1 · abcdef", "capabilities", multi=True)
    bad = tmp_path / "info.json"
    bad.write_text("[1, 2]", encoding="utf-8")
    old = tmp_path / "old.md"
    old.write_text(SAMPLE.replace("personal collection", "private collection"), encoding="utf-8")
    assert question_cli.main(["--diff", "CAP-01", "--old-file", str(old), "--info-json", str(bad), "--project-root", str(root)], out=io.BytesIO()) == 1
    assert "--info-json" in capsys.readouterr().err


def test_page_escapes_markup_in_element_text():
    doc = make_doc(caps=["Do <b>x</b> & y."])
    assert "&lt;b&gt;x&lt;/b&gt; &amp; y." in render_page(doc, "Stand v1 · abcdef", None)


def test_a_long_non_goal_or_an_unfit_pick_list_is_asked_as_accept_reject_never_cut():
    long_text = "Not " + "a very long promise " * 15                       # over the description limit: the label and description would cut it
    qs = group_questions(make_doc(ngs=[long_text, "Not short."]), "Stand v1 · abcdef", "non_goals")
    assert [q["multiSelect"] for q in qs] == [False] and long_text in qs[0]["options"][0]["preview"]
    wide = make_doc(ngs=["Not " + "w" * 190 + str(i) for i in range(4)])
    qs = group_questions(wide, "Stand v1 · abcdef", "non_goals")
    assert [len(q["options"]) for q in qs] == [4] and all(len(q["preview"]) <= PREVIEW_MAX_CHARS for q in qs)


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


def test_cli_diff_payload_and_group_with_diff_refused(tmp_path):
    root = project(tmp_path)
    old = tmp_path / "old.md"
    old.write_text(SAMPLE.replace("personal collection", "private collection"), encoding="utf-8")
    out = io.BytesIO()
    assert question_cli.main(["--diff", "CAP-01", "--old-file", str(old), "--project-root", str(root)], out=out) == 0
    (q,) = json.loads(out.getvalue().decode("utf-8"))["questions"]
    assert q["header"] == "Intent diff" and [o["label"] for o in q["options"]] == ["Take the new version", "Keep the old one"]
    assert question_cli.main(["capabilities", "--diff", "CAP-01", "--old-file", str(old), "--project-root", str(root)], out=io.BytesIO()) == 1


def test_a_later_call_is_bound_to_the_plan_and_an_oversize_preview_needs_an_explicit_flag(tmp_path, capsys):
    caps = [("Capability sentence number %d, long enough to look real. " % i) * 20 for i in range(12)]
    root = project(tmp_path, format_intent(make_doc(caps=caps)))
    capsys.readouterr()
    assert question_cli.main(["capabilities", "--project-root", str(root)], out=io.BytesIO()) == 0
    plan = capsys.readouterr().err.split(";")[0].split()[-1]
    assert question_cli.main(["capabilities", "--project-root", str(root), "--call", "1", "--plan", plan], out=io.BytesIO()) == 0
    assert question_cli.main(["capabilities", "--project-root", str(root), "--plan", "000000"], out=io.BytesIO()) == 1
    assert "changed since call 1" in capsys.readouterr().err
    huge = project(tmp_path / "big", format_intent(make_doc(caps=["x" * (PREVIEW_MAX_CHARS + 10)])))
    assert question_cli.main(["capabilities", "--project-root", str(huge)], out=io.BytesIO()) == 1
    assert question_cli.main(["capabilities", "--project-root", str(huge), "--allow-oversize"], out=io.BytesIO()) == 0
