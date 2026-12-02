"""U2c: the F11 rule for CHANGED confirmed elements (``evaluate_change``) and the check around it.

In-process and stdlib-only: the recorder writes real records, git is faked. No subprocess.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended, never shadowing scripts/tools)
from _intent_question_helpers import make_doc, records_for  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_confirmation_rule import evaluate, evaluate_change
from lib.intent_parser import format_intent
from lib.intent_question import group_questions

pytestmark = pytest.mark.covers("FR-01.11/AC69")  # the confirmation check joins the one set of finishing checks


def _doc(*, caps=("Take a description to a deployed app.",), ngs=("Not a hosting provider.",), status="assumption"):
    doc = make_doc(caps=caps, ngs=ngs)
    for key in ("intent", "non_goals", "capabilities", "scenarios"):
        for el in doc[key]:
            el["status"] = status
    return doc


# ------------------------------------------------------------------ F11: changed confirmed elements
def _confirmed(**kw):
    return _doc(status="confirmed", **kw)


def _cap_demoted(**kw):
    """Everything confirmed except CAP-01, which is set back to assumption."""
    doc = _confirmed(**kw)
    doc["capabilities"][0]["status"] = "assumption"
    return doc


def _records(root: Path, doc: dict, tuid: str):
    text = format_intent(doc)
    qs = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "capabilities")
    recs = records_for(qs, text, {q["question"]: "Accept" for q in qs})
    assert recs and all(r["verified"] for r in recs)
    ic.append_records(root, "s1", tuid, recs)


def _drops(root: Path) -> dict[str, str]:
    d = root / ic.CONFIRM_DIR_REL
    return {p.name: p.read_bytes().decode().replace("\r\n", "\n") for p in sorted(d.glob("*.jsonl"))}


def test_reworded_confirmed_cap_set_back_to_assumption_needs_a_record_of_the_change(tmp_path):
    base_doc = _confirmed()
    _records(tmp_path, base_doc, "t1")
    base_files, base_text = _drops(tmp_path), format_intent(base_doc)
    new_text = format_intent(_cap_demoted(caps=("Take a description to a running app.",)))   # reworded AND demoted: evaluate() sees no confirmed CAP
    assert not [p for p in evaluate(new_text, base_files) if "CAP-01" in p]
    red = evaluate_change(base_text, new_text, base_files, base_files)
    assert len(red) == 1 and "CAP-01" in red[0] and "reworded" in red[0]
    _records(tmp_path, _confirmed(caps=("Take a description to a running app.",)), "t2")   # the person answers a change question
    assert evaluate_change(base_text, new_text, _drops(tmp_path), base_files) == []


def test_removed_confirmed_element_needs_a_record_naming_it(tmp_path):
    base_doc = _confirmed()
    _records(tmp_path, base_doc, "t1")
    base_files, base_text = _drops(tmp_path), format_intent(base_doc)
    gone = _confirmed()
    gone["capabilities"] = []
    red = evaluate_change(base_text, format_intent(gone), base_files, base_files)
    assert any("CAP-01" in p and "removed" in p for p in red)


def test_unchanged_assumption_new_and_still_confirmed_elements_add_nothing(tmp_path):
    base_doc = _confirmed()
    _records(tmp_path, base_doc, "t1")
    files, base_text = _drops(tmp_path), format_intent(base_doc)
    assert evaluate_change(base_text, base_text, files, files) == []                         # nothing changed
    demoted = format_intent(_cap_demoted())
    red = evaluate_change(base_text, demoted, files, files)                                  # same text, only demoted: still a decision moved
    assert len(red) == 1 and "CAP-01" in red[0] and "set back" in red[0]
    _records(tmp_path, base_doc, "t2")                                                       # an ACCEPT of the same text would confirm it again
    assert len(evaluate_change(base_text, demoted, _drops(tmp_path), files)) == 1
    qs = group_questions(base_doc, "Stand v1 · " + ic.short_digest(base_doc), "capabilities")
    ic.append_records(tmp_path, "s1", "t3", records_for(qs, base_text, {q["question"]: "Reject" for q in qs}))      # a reject backs the demotion
    assert evaluate_change(base_text, demoted, _drops(tmp_path), files) == []
    assert evaluate_change(None, base_text, files, {}) == []                                 # no intent at the base
    assert "cannot verify" in evaluate_change("not an intent file", base_text, files, files)[0]   # unparseable base is blind, not clean
    still = format_intent(_confirmed(caps=("Changed text.",)))
    assert evaluate_change(base_text, still, files, files) == []                             # evaluate() owns this exit
    assert any("hash mismatch" in p for p in evaluate(still, files))


def test_an_assumption_at_the_base_may_be_reworded_freely():
    base = format_intent(_doc())
    assert evaluate_change(base, format_intent(_doc(caps=("Reworded.",))), {}, {}) == []


# ------------------------------------------------------------------ the F11 check around the rule
def test_f11_check_reds_a_confirmed_cap_removed_without_a_record(tmp_path, monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    base_doc = _confirmed()
    _records(tmp_path, base_doc, "t1")
    files, base_text = _drops(tmp_path), format_intent(base_doc)
    gone = _confirmed()
    gone["capabilities"] = []
    shows = {"head": format_intent(gone), "base": base_text}
    monkeypatch.setattr(chk, "git_context", lambda *_: "work_tree")
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: [ic.INTENT_REL])
    monkeypatch.setattr(chk, "_show", lambda _r, commit, _rel: shows[commit])
    monkeypatch.setattr(chk, "_branch_base_commit", lambda *_: "base")
    monkeypatch.setattr(chk, "_drop_files", lambda _r, commit: files)
    res = chk.check_intent_confirmation(tmp_path, "r", "head")
    assert res.is_failure and "CAP-01" in res.detail and "removed" in res.detail
    monkeypatch.setattr(chk, "_drop_files", lambda _r, commit: files if commit == "head" else None)
    assert "cannot be read" in chk._changed(tmp_path, "head", shows["head"], files)[0]


def test_f11_names_a_gitignored_record_file_and_a_git_read_failure(tmp_path, monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    _records(tmp_path, _confirmed(), "t1")
    monkeypatch.setattr(chk, "git_context", lambda *_: "work_tree")
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: ["src/a.py"])
    monkeypatch.setattr(chk, "_drop_files", lambda *_: {})
    monkeypatch.setattr(chk, "_ignored", lambda *_: True)
    res = chk.check_intent_confirmation(tmp_path, "r", "c")
    assert res.is_failure and "gitignored" in res.detail
    monkeypatch.setattr(chk, "_ignored", lambda *_: False)
    assert "not in the commit" in chk.check_intent_confirmation(tmp_path, "r", "c").detail
    monkeypatch.setattr(chk, "_drop_files", lambda *_: None)                 # git cannot say: never "not in the commit"
    res = chk.check_intent_confirmation(tmp_path, "r", "c")
    assert res.is_failure and "could not list" in res.detail


def test_deleting_the_whole_file_removes_every_confirmed_element(tmp_path, monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    _records(tmp_path, _confirmed(), "t1")
    files, base_text = _drops(tmp_path), format_intent(_confirmed())
    assert any("CAP-01" in p and "removed" in p for p in evaluate_change(base_text, None, files, files))
    monkeypatch.setattr(chk, "git_context", lambda *_: "work_tree")
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: [ic.INTENT_REL])
    monkeypatch.setattr(chk, "_show", lambda _r, commit, _rel: base_text if commit == "base" else None)
    monkeypatch.setattr(chk, "_run_git", lambda *a, **k: (0, "", ""))                  # ls-tree: the file is absent at the head
    monkeypatch.setattr(chk, "_branch_base_commit", lambda *_: "base")
    monkeypatch.setattr(chk, "_drop_files", lambda *_: files)
    assert chk.check_intent_confirmation(tmp_path, "r", "head").is_failure
    monkeypatch.setattr(chk, "_show", lambda *_: None)                                  # never had one: nothing to confirm
    assert chk.check_intent_confirmation(tmp_path, "r", "head").is_failure is False


def test_a_keep_the_old_answer_or_an_accept_of_the_old_text_does_not_back_a_rewording(tmp_path):
    base_doc = _confirmed()
    _records(tmp_path, base_doc, "t1")
    base_files, base_text = _drops(tmp_path), format_intent(base_doc)
    new_text = format_intent(_cap_demoted(caps=("Take a description to a running app.",)))
    qs = group_questions(base_doc, "Stand v1 · " + ic.short_digest(base_doc), "capabilities")
    ic.append_records(tmp_path, "s1", "t2", records_for(qs, base_text, {q["question"]: "Reject" for q in qs}))
    assert len(evaluate_change(base_text, new_text, _drops(tmp_path), base_files)) == 1        # rejected, then reworded anyway
    ic.append_records(tmp_path, "s1", "t3", records_for(qs, base_text, {q["question"]: "Accept" for q in qs}))
    assert len(evaluate_change(base_text, new_text, _drops(tmp_path), base_files)) == 1        # accept of the OLD text


def test_a_removal_is_backed_only_by_an_unticked_pick_list_candidate(tmp_path):
    base_doc = _doc(status="confirmed", ngs=("Not a hosting provider.", "Not an IDE."))
    base_text = format_intent(base_doc)
    qs = group_questions(base_doc, "Stand v1 · " + ic.short_digest(base_doc), "non_goals")
    assert len(qs) == 1 and qs[0]["multiSelect"]
    labels = [o["label"] for o in qs[0]["options"]]
    ic.append_records(tmp_path, "s1", "t1", records_for(qs, base_text, {qs[0]["question"]: ", ".join(labels)}))
    base_files = _drops(tmp_path)
    gone = _doc(status="confirmed", ngs=("Not a hosting provider.",))
    gone_text = format_intent(gone)
    assert [p.split(":")[0] for p in evaluate_change(base_text, gone_text, base_files, base_files)] == ["NG-02"]      # removed, no record
    ic.append_records(tmp_path, "s1", "t2", records_for(qs, base_text, {qs[0]["question"]: labels[0]}))               # the person unticks it
    assert evaluate_change(base_text, gone_text, _drops(tmp_path), base_files) == []
    caps = _confirmed()
    caps["capabilities"] = []
    cap_base = format_intent(_confirmed())
    cq = group_questions(_confirmed(), "Stand v1 · " + ic.short_digest(_confirmed()), "capabilities")
    ic.append_records(tmp_path, "s2", "t3", records_for(cq, cap_base, {q["question"]: "Accept" for q in cq}))
    files = _drops(tmp_path)
    assert evaluate_change(cap_base, format_intent(caps), files, {}) != []        # an accept never backs a removal


def test_an_unreadable_merge_base_intent_is_cannot_verify_not_a_new_file(tmp_path, monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    monkeypatch.setattr(chk, "_branch_base_commit", lambda *_: "base")
    monkeypatch.setattr(chk, "_drop_files", lambda *_: {})
    monkeypatch.setattr(chk, "_show", lambda *_: None)
    monkeypatch.setattr(chk, "_run_git", lambda *a, **k: (128, "", "boom"))
    assert "cannot be read" in chk._changed(tmp_path, "head", "x", {})[0]
    monkeypatch.setattr(chk, "_run_git", lambda *a, **k: (0, "", ""))                  # really absent at the base: every element new
    assert chk._changed(tmp_path, "head", format_intent(_doc()), {}) == []


def test_a_later_unverified_no_beats_an_earlier_accept(tmp_path):
    base_doc = _confirmed()
    _records(tmp_path, base_doc, "t1")
    base_files, base_text = _drops(tmp_path), format_intent(base_doc)
    new_text = format_intent(_cap_demoted(caps=("Take a description to a running app.",)))
    _records(tmp_path, _confirmed(caps=("Take a description to a running app.",)), "t2")
    assert evaluate_change(base_text, new_text, _drops(tmp_path), base_files) == []
    qs = group_questions(_confirmed(), "Stand v1 · wrong", "capabilities")                  # a stale stand line: the record is unverified
    ic.append_records(tmp_path, "s1", "t3", records_for(qs, new_text, {q["question"]: "Reject" for q in qs}))
    assert len(evaluate_change(base_text, new_text, _drops(tmp_path), base_files)) == 1       # the later answer wins
