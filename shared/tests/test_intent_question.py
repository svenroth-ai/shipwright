"""U2a2: the question builder of intent.md and its command-line tool.

All in-process and stdlib-only: the builder output is fed to the U2a1 recorder's own verification
(``build_records``), the CLI is driven through ``main(argv)``, and projects live in ``tmp_path``.
No subprocess, no git.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended: shared/tests/tools must not shadow scripts/tools)
from _intent_question_helpers import SAMPLE, all_questions, load_cli, make_doc, project, records_for  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_parser import format_intent, parse_intent
from lib.intent_question import OVERSIZE_NOTE, PREVIEW_MAX_CHARS, diff_questions, group_questions, split_calls

pytestmark = pytest.mark.covers("FR-01.16")  # the intent.md format and its confirmation flow; no AC is claimed

question_cli = load_cli("intent_confirm_question")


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
    vis = [q for q in group_questions(parse_intent(text), "Stand v1 · " + ic.short_digest(parse_intent(text)), "capabilities", None, "en")]
    assert len(vis) > 1 and all(r["verified"] for r in records_for(vis, text, {q["question"]: "Accept" for q in vis}))      # the shape a panel shows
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


@pytest.mark.parametrize("count, sizes", [(1, None), (2, [2]), (5, [3, 2]), (9, [3, 3, 3]), (13, [4, 3, 3, 3])])
def test_a_pick_list_never_has_a_single_option(count, sizes):
    text = format_intent(make_doc(ngs=[f"Not goal number {i}." for i in range(1, count + 1)]))
    qs = [q for q in all_questions(parse_intent(text)) if q["header"] == "Intent: NGs"]
    if sizes is None:         # a lone element is asked as Accept / Reject, still verifiable
        assert [o["label"] for o in qs[0]["options"]] == ["Accept", "Reject"] and not qs[0]["multiSelect"]
    else:
        assert [len(q["options"]) for q in qs] == sizes
    assert all(r["verified"] for q in qs for r in records_for([q], text, {q["question"]: q["options"][0]["label"]}))


def test_a_long_non_goal_or_an_unfit_pick_list_is_asked_as_accept_reject_never_cut():
    long_text = "Not " + "a very long promise " * 15                       # over the description limit: the label and description would cut it
    qs = group_questions(make_doc(ngs=[long_text, "Not short."]), "Stand v1 · abcdef", "non_goals")
    assert [q["multiSelect"] for q in qs] == [False] and long_text in qs[0]["options"][0]["preview"]
    wide = make_doc(ngs=["Not " + "w" * 190 + str(i) for i in range(4)])
    qs = group_questions(wide, "Stand v1 · abcdef", "non_goals")
    assert [len(q["options"]) for q in qs] == [4] and all(len(q["preview"]) <= PREVIEW_MAX_CHARS for q in qs)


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
    (visible,) = diff_questions(old, new, stand, ["CAP-01"], {"CAP-01": {"included": "Collection, Pantry search", "moves": "FR-01.02, FR-01.03"}}, None, "en")
    (rec,) = records_for([visible], new_text, {visible["question"]: "Take the new version"}, rendered=False)      # the real gate, no bypass
    assert rec["verified"] and rec["action"] == "accept", rec["verify_note"]
    with pytest.raises(ValueError):
        diff_questions(old, new, stand, ["CAP-09"])
    (fresh,) = diff_questions(None, new, stand, ["CAP-02"])
    assert "no earlier text" in fresh["options"][0]["preview"]


def test_diff_refuses_an_unchanged_element_and_asks_a_repeated_id_once():
    doc = parse_intent(SAMPLE)
    with pytest.raises(ValueError):
        diff_questions(doc, doc, "Stand v1 · abcdef", ["CAP-01"])
    new = parse_intent(SAMPLE.replace("personal collection", "private collection"))
    assert len(diff_questions(doc, new, "Stand v2 · abcdef", ["CAP-01", "CAP-01"])) == 1


# ------------------------------------------------------------------ the question CLI, in process
def _old_file(tmp_path):
    old = tmp_path / "old.md"
    old.write_text(SAMPLE.replace("personal collection", "private collection"), encoding="utf-8")
    return old


def test_cli_runs_through_main_with_lf_bytes_and_clear_refusals(tmp_path):
    root = project(tmp_path)
    out = io.BytesIO()
    assert question_cli.main(["--lang", "preview", "all", "--project-root", str(root)], out=out) == 0
    payload = json.loads(out.getvalue().decode("utf-8"))
    assert len(payload["questions"]) == 4 and b"\r" not in out.getvalue()
    assert question_cli.main(["--lang", "preview", "--diff", "CAP-01", "--project-root", str(root)], out=io.BytesIO()) == 1


def test_cli_diff_payload_names_a_file_source_and_group_with_diff_is_refused(tmp_path):
    root, old = project(tmp_path), _old_file(tmp_path)
    out = io.BytesIO()
    assert question_cli.main(["--lang", "preview", "--diff", "CAP-01", "--old-file", str(old), "--project-root", str(root)], out=out) == 0
    (q,) = json.loads(out.getvalue().decode("utf-8"))["questions"]
    assert q["header"] == "Intent diff" and [o["label"] for o in q["options"]] == ["Take the new version", "Keep the old one"]
    assert "OLD from a file supplied by the assistant, not from git history" in q["options"][0]["preview"]
    assert question_cli.main(["--lang", "preview", "capabilities", "--diff", "CAP-01", "--old-file", str(old), "--project-root", str(root)], out=io.BytesIO()) == 1


def test_a_ref_as_the_old_source_carries_no_file_note(tmp_path, monkeypatch):
    root = project(tmp_path)
    monkeypatch.setattr(question_cli, "_old_from_ref", lambda r, ref: parse_intent(_old_file(tmp_path).read_text(encoding="utf-8")))
    out = io.BytesIO()
    assert question_cli.main(["--lang", "preview", "--diff", "CAP-01", "--old-ref", "main", "--project-root", str(root)], out=out) == 0
    assert "supplied by the assistant" not in out.getvalue().decode("utf-8")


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
    with pytest.raises(ValueError):
        question_cli._old_from_ref(tmp_path, "--upload-pack=x")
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
    root, old = project(tmp_path), _old_file(tmp_path)
    with pytest.raises(ValueError):
        group_questions(parse_intent(SAMPLE), "Stand v1 · abcdef", "capabilities", multi=True)
    bad = tmp_path / "info.json"
    bad.write_text("[1, 2]", encoding="utf-8")
    assert question_cli.main(["--lang", "preview", "--diff", "CAP-01", "--old-file", str(old), "--info-json", str(bad), "--project-root", str(root)], out=io.BytesIO()) == 1
    assert "--info-json" in capsys.readouterr().err


def test_no_pick_list_asks_the_non_goals_as_accept_reject(tmp_path):
    root = project(tmp_path, format_intent(make_doc(caps=["Do a thing."], ngs=["Not one.", "Not two.", "Not three."])))
    for argv, multi in ((["non_goals"], True), (["non_goals", "--no-pick-list"], False)):
        out = io.BytesIO()
        assert question_cli.main(["--lang", "preview", *argv, "--project-root", str(root)], out=out) == 0
        (q,) = json.loads(out.getvalue().decode("utf-8"))["questions"]
        assert q["multiSelect"] is multi and (["Accept", "Reject"] == [o["label"] for o in q["options"]]) is (not multi)


def test_a_file_without_elements_says_so_instead_of_naming_a_call(tmp_path, capsys):
    root = project(tmp_path, "---\nintent_version: 1\nproduct: Demo\n---\n")
    capsys.readouterr()
    assert question_cli.main(["--lang", "preview", "all", "--project-root", str(root)], out=io.BytesIO()) == 1
    assert "no elements to confirm" in capsys.readouterr().err


def test_a_later_call_needs_the_plan_and_is_bound_to_it(tmp_path, capsys):
    caps = [("Capability sentence number %d, long enough to look real. " % i) * 20 for i in range(12)]
    root = project(tmp_path, format_intent(make_doc(caps=caps)))
    capsys.readouterr()
    assert question_cli.main(["--lang", "preview", "capabilities", "--project-root", str(root)], out=io.BytesIO()) == 0
    plan = capsys.readouterr().err.split(";")[0].split()[-1]
    assert question_cli.main(["--lang", "preview", "capabilities", "--project-root", str(root), "--call", "1", "--plan", plan], out=io.BytesIO()) == 0
    assert question_cli.main(["--lang", "preview", "capabilities", "--project-root", str(root), "--plan", "000000"], out=io.BytesIO()) == 1
    assert "changed since call 1" in capsys.readouterr().err
    assert question_cli.main(["--lang", "preview", "capabilities", "--project-root", str(root), "--call", "2"], out=io.BytesIO()) == 1
    assert "--plan" in capsys.readouterr().err
    assert question_cli.main(["--lang", "preview", "capabilities", "--project-root", str(root), "--call", "99", "--plan", plan], out=io.BytesIO()) == 1
    assert "does not exist" in capsys.readouterr().err


def test_all_with_a_later_call_needs_the_plan_too(tmp_path, capsys):
    root = project(tmp_path)
    assert question_cli.main(["--lang", "preview", "all", "--project-root", str(root), "--call", "2"], out=io.BytesIO()) == 1
    assert "--plan" in capsys.readouterr().err


def test_an_oversize_preview_needs_an_opt_in_and_its_record_is_unverified_without_the_oversize_fact(tmp_path, capsys):
    text = format_intent(make_doc(caps=["x" * (PREVIEW_MAX_CHARS + 10)]))
    huge = project(tmp_path, text)
    capsys.readouterr()
    assert question_cli.main(["--lang", "preview", "capabilities", "--project-root", str(huge)], out=io.BytesIO()) == 1
    assert "--allow-oversize" not in capsys.readouterr().err                  # the refusal does not teach the agent the flag
    out = io.BytesIO()
    assert question_cli.main(["--lang", "preview", "capabilities", "--project-root", str(huge), "--allow-oversize"], out=out) == 0
    (q,) = json.loads(out.getvalue().decode("utf-8"))["questions"]
    assert q["header"] == "Intent: CAP!" and len(q["header"]) <= 12 and OVERSIZE_NOTE in q["question"]
    assert all(o["preview"].split("\n")[2] == OVERSIZE_NOTE for o in q["options"])       # right after the Stand line: a cut panel keeps it
    (rec,) = records_for([q], text, {q["question"]: "Accept"})
    assert not rec["verified"] and "longer than" in rec["verify_note"]                   # an oversize question text is never evidence
    assert OVERSIZE_NOTE not in json.dumps(rec)                                           # the record does not carry the OVERSIZE fact (only the human sees the note)
