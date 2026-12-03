"""U2b-2: the recompute-equality gate, the question hash and writer version, and the stale-lock takeover.

In-process, stdlib only. The questions here are built by the real builders (``lang="en"|"de"``), so the gate runs for real; the
pointer refusals (main checkout, finished run) are in ``test_intent_confirmation_active_root.py``.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from lib import intent_confirm_lock as lock
from lib import intent_confirmation as ic
from lib.intent_confirmation_rule import evaluate
from lib.intent_parser import format_intent, parse_intent
from lib.intent_question import GROUPS, diff_questions, group_questions
from lib.intent_recompute import question_sha256, recompute_problem
from shared.tests._intent_confirmation_fixtures import hook
from shared.tests._intent_question_helpers import SAMPLE, make_doc, records_for

pytestmark = pytest.mark.covers("FR-01.11/AC73")


def _de(doc):
    return {e["id"]: {"name": e.get("name") and f"{e['name']} auf Deutsch", "text": f"Deutscher Text zu {e['id']}."}
            for key in GROUPS.values() for e in doc[key]}


def _stand(doc):
    return "Stand v1 · " + ic.short_digest(doc)


def _q(group="capabilities", lang="en", doc=None):
    doc = doc or parse_intent(SAMPLE)
    return group_questions(doc, _stand(doc), group, None, lang, _de(doc) if lang == "de" else None)[0]


def _record(q, text=SAMPLE, answer="Accept", de=None):
    (rec,) = records_for([q], text, {q["question"]: answer}, rendered=False, de=de)   # never turn a preview into text: the gate is the subject
    return rec


def test_the_unchanged_builder_output_is_verified_and_carries_the_question_hash():
    q = _q()
    rec = _record(q)
    assert rec["verified"] and rec["verify_note"] == "" and rec["question_sha256"] == question_sha256(q["question"])
    assert rec["writer"] == ic.WRITER and ic.is_verified(rec)


def test_a_question_that_differs_by_one_character_is_not_verified_and_the_reason_names_question_text():
    q = _q()
    changed = {**q, "question": q["question"].replace("main things", "main thing")}
    rec = _record(changed)
    assert not rec["verified"] and "recompute mismatch in question_text" in rec["verify_note"]
    assert rec["question_sha256"] == question_sha256(changed["question"])       # the hash is of what was asked, not of what was expected


def test_prose_that_inverts_the_meaning_is_refused_even_with_every_element_line_intact():
    doc = make_doc(ngs=["Not a hosting platform.", "Not an IDE."])
    text = format_intent(doc)
    q = _q("non_goals", doc=doc)
    wrong = {**q, "question": q["question"].replace("Haken Sie an", "Tick").replace("Tick the ones that hold; an unticked one is dropped.",
                                                                                   "Tick the ones that are WRONG.")}
    assert wrong["question"] != q["question"]
    rec = _record(wrong, text, q["options"][0]["label"])
    assert not rec["verified"] and "question_text" in rec["verify_note"]


@pytest.mark.parametrize("field,edit", [
    ("header", lambda q: {**q, "header": "Intent: NGs" if q["header"] != "Intent: NGs" else "Intent"}),
    ("multiSelect", lambda q: {**q, "multiSelect": True}),
    ("options", lambda q: {**q, "options": [{**q["options"][0], "description": "Changed."}, *q["options"][1:]]}),
    ("options", lambda q: {**q, "options": [{**q["options"][0], "label": "Reject"}, *q["options"][1:]]}),
    ("options", lambda q: {**q, "options": [{**o, "preview": "x"} for o in q["options"]]}),
    ("options", lambda q: {**q, "options": list(reversed(q["options"]))}),
])
def test_every_other_field_is_compared_and_named(field, edit):
    q = _q()
    rec = _record(edit(q), answer=q["options"][0]["label"] if field != "options" else "Accept")
    assert not rec["verified"] and f"recompute mismatch in {field}" in rec["verify_note"], rec["verify_note"]


def test_a_multi_select_for_an_id_that_is_not_a_non_goal_is_refused_with_the_field_named():
    q = _q()
    pick = {**q, "multiSelect": True, "options": [{"label": "CAP-01 Collection", "description": "Keep recipes."},
                                                   {"label": "CAP-02 Pantry search", "description": "Find a recipe."}]}
    assert "multiSelect" in recompute_problem(pick, SAMPLE, None)
    rec = _record(pick, answer="CAP-01 Collection")
    assert not rec["verified"] and "recompute mismatch in multiSelect" in rec["verify_note"]
    assert recompute_problem({**pick, "options": []}, SAMPLE, None).startswith("recompute mismatch in multiSelect")


def test_a_pick_list_of_non_goals_is_verified_and_a_changed_one_is_not():
    doc = make_doc(ngs=["Not a hosting platform.", "Not an IDE.", "Not a CRM."])
    text = format_intent(doc)
    q = _q("non_goals", doc=doc)
    assert q["multiSelect"] and _record(q, text, q["options"][0]["label"])["verified"]
    assert not _record({**q, "multiSelect": False}, text, q["options"][0]["label"])["verified"]


def test_the_stand_line_must_hold_the_files_digest_and_exactly_once():
    q = _q()
    stale = {**q, "question": q["question"].replace(ic.short_digest(parse_intent(SAMPLE)), "000000")}
    assert "Stand line" in recompute_problem(stale, SAMPLE, None)
    twice = {**q, "question": q["question"] + "\n" + _stand(parse_intent(SAMPLE))}
    assert "Stand line" in recompute_problem(twice, SAMPLE, None)
    assert recompute_problem({**q, "question": q["question"].replace("Stand v1", "Stand v7")}, SAMPLE, None) is None   # vN is a reading aid, the six hex characters bind
    assert recompute_problem(q, "no front matter", None).startswith("recompute mismatch: intent.md is unparseable")


def test_a_german_question_is_bound_to_the_committed_sidecar_and_needs_it():
    doc = parse_intent(SAMPLE)
    q = _q(lang="de", doc=doc)
    assert _record(q, de=_de(doc))["verified"]
    assert recompute_problem(q, SAMPLE, None) is not None                                    # no sidecar: no German line can be rebuilt
    other = {**_de(doc), "CAP-01": {"name": "Sammlung", "text": "Etwas ganz anderes."}}
    assert recompute_problem(q, SAMPLE, json.dumps(other)) is not None                     # another translation than the one shown
    assert recompute_problem(q, SAMPLE, "not json") is not None


def test_the_change_flow_question_is_recomputed_around_its_old_text_and_notes():
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    text = format_intent(new)
    stand = _stand(new)
    (q,) = diff_questions(old, new, stand, ["CAP-01"], {"CAP-01": {"included": "tagging now"}}, None, "en")
    assert _record(q, text, "Take the new version")["verified"]
    (de_q,) = diff_questions(old, new, stand, ["CAP-01"], None, None, "de", _de(new))
    assert _record(de_q, text, "Neue Fassung übernehmen", de=_de(new))["verified"]
    swapped = {**q, "question": q["question"].replace("Which version should stand?", "Which version should go?")}
    assert "question_text" in _record(swapped, text, "Take the new version")["verify_note"]
    relabelled = {**q, "options": [{**q["options"][0], "description": "Use the old text."}, q["options"][1]]}
    assert "recompute mismatch in options" in _record(relabelled, text, "Take the new version")["verify_note"]
    assert "recompute mismatch" in _record({**q, "question": "CAP-09 was changed. Which version should stand?\n" + stand}, text)["verify_note"]


def test_a_record_of_an_older_writer_or_without_the_question_hash_is_read_as_unverified(tmp_path):
    text = SAMPLE.replace("[confirmed]", "[assumption]").replace("- CAP-02 Pantry search: Find a recipe by what is in the pantry. [assumption]",
                                                                   "- CAP-02 Pantry search: Find a recipe by what is in the pantry. [assumption]")
    doc = parse_intent(text)
    text = text.replace("Keep recipes in a personal collection. [assumption]", "Keep recipes in a personal collection. [confirmed]")
    doc = parse_intent(text)
    q = group_questions(doc, _stand(doc), "capabilities", None, "en")[0]
    good = _record(q, text)
    assert good["verified"] and evaluate(text, _written(tmp_path / "a", good)) == []
    old = {k: v for k, v in good.items() if k != "question_sha256"}
    for bad in ({**old}, {**good, "writer": "intent_confirmation_hook/1"}, {**old, "writer": "intent_confirmation_hook/1"},
                {**good, "question_sha256": "abc"}):
        problems = evaluate(text, _written(tmp_path / str(len(str(bad))), bad))
        assert any("CAP-01: latest record is not verified" in p for p in problems), (bad.get("writer"), problems)
    assert not any("not written by the confirmation hook" in p for p in evaluate(text, _written(tmp_path / "o", {**good, "writer": "intent_confirmation_hook/1"})))


def _written(root: Path, rec: dict) -> dict:
    ic.append_records(root, "s1", "t1", [rec])
    return {p.name: p.read_text(encoding="utf-8") for p in (root / ic.CONFIRM_DIR_REL).glob("*.jsonl")}


# ---------------------------------------------------------------------------- the stale-lock takeover race
def _stale(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    old = time.time() - 3600
    os.utime(path, (old, old))


def test_a_stale_lock_is_taken_over_once(tmp_path):
    path = tmp_path / "locks" / "s1"
    _stale(path)
    assert lock.take_over_stale(path) is True and not path.exists()
    assert lock.take_over_stale(path) is False                    # nothing to take over
    path.write_bytes(b"")
    assert lock.take_over_stale(path) is False and path.exists()    # a fresh lock is left alone


def test_a_second_taker_is_turned_away_while_one_is_moving_the_lock(tmp_path):
    path = tmp_path / "locks" / "s1"
    _stale(path)
    guard = path.with_name(path.name + ".takeover")
    os.close(os.open(str(guard), os.O_CREAT | os.O_EXCL | os.O_WRONLY))        # taker B is inside its takeover
    assert lock.take_over_stale(path) is False and path.exists()                # taker A leaves the lock alone
    old = time.time() - 3600
    os.utime(guard, (old, old))                                                  # B crashed: its guard is dropped, the next try works
    assert lock.take_over_stale(path) is False and not guard.exists()
    assert lock.take_over_stale(path) is True


def test_a_live_lock_that_replaced_the_stale_one_during_the_move_is_put_back(tmp_path, monkeypatch):
    """Forced interleaving of the case the guard cannot cover: the stale holder was only slow, it releases and a new holder creates its
    lock after the taker has seen the old one and before the taker moves it. The taker must notice and put the live lock back."""
    path = tmp_path / "locks" / "s1"
    _stale(path)
    real_replace, calls = os.replace, []

    def interleaved(src, dst):
        if not calls:
            calls.append("swap")
            path.unlink()                                                        # the slow holder releases ...
            os.close(os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY))   # ... and a new holder takes the lock (held by existence)
        return real_replace(src, dst)

    monkeypatch.setattr(lock.os, "replace", interleaved)
    assert lock.take_over_stale(path) is False                                   # the taker refuses what it moved: it was the new holder's lock
    monkeypatch.undo()
    assert path.exists(), "the live lock must be back in place"
    with pytest.raises(FileExistsError):                                         # so nobody else can create their own
        os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    assert not list(path.parent.glob("*.stale*")) and not list(path.parent.glob("*.takeover")), "nothing may be left behind"


def test_acquire_gives_the_lock_once_and_append_records_still_works_through_it(tmp_path):
    path = tmp_path / "locks" / "s1"
    fd = lock.acquire(path)
    assert fd is not None
    os.close(fd)
    path.unlink()
    q = _q()
    assert ic.append_records(tmp_path, "s1", "t1", [_record(q)]) == 1


def _git(root, *argv):
    import subprocess
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *argv], check=True, capture_output=True)


def test_the_hook_reads_the_sidecar_as_committed_never_the_working_copy_and_records_the_hash(tmp_path):
    _git(tmp_path, "init", "-q")
    plan = tmp_path / ".shipwright" / "planning"
    plan.mkdir(parents=True)
    (plan / "intent.md").write_text(SAMPLE, encoding="utf-8", newline="\n")
    doc = parse_intent(SAMPLE)
    sidecar = plan / "intent.de.json"
    sidecar.write_text(json.dumps(_de(doc), ensure_ascii=False), encoding="utf-8")
    q = _q(lang="de", doc=doc)
    base = {"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion", "session_id": "s1", "cwd": str(tmp_path),
            "tool_input": {"questions": [q]}, "tool_response": {"answers": {q["question"]: "Annehmen"}}}

    def last():
        return json.loads([ln for p in (tmp_path / ic.CONFIRM_DIR_REL).glob("*.jsonl") for ln in p.read_text(encoding="utf-8").splitlines()][-1])

    hook.handle_payload({**base, "tool_use_id": "toolu_0"})               # the sidecar exists only in the working tree: not committed
    assert not last()["verified"] and "recompute mismatch" in last()["verify_note"]
    _git(tmp_path, "add", ".shipwright/planning/intent.de.json")
    _git(tmp_path, "commit", "-q", "-m", "sidecar")
    hook.handle_payload({**base, "tool_use_id": "toolu_1"})
    rec = last()
    assert rec["verified"] and rec["question_sha256"] == question_sha256(q["question"]) and rec["writer"] == "intent_confirmation_hook/2"
    edited = {**_de(doc), "CAP-01": {"name": "Sammlung", "text": "Etwas ganz anderes."}}
    sidecar.write_text(json.dumps(edited, ensure_ascii=False), encoding="utf-8")      # an edit of the working copy changes nothing
    hook.handle_payload({**base, "tool_use_id": "toolu_2"})
    assert last()["verified"]
    _git(tmp_path, "commit", "-q", "-am", "edited sidecar")                            # only a commit changes what the gate accepts
    hook.handle_payload({**base, "tool_use_id": "toolu_3"})
    assert not last()["verified"]


def test_an_unreadable_sidecar_is_named_and_a_release_only_removes_the_holders_own_lock(tmp_path):
    q = _q(lang="de")
    assert "German sidecar is unreadable" in recompute_problem({**q, "question": q["question"] + "x"}, SAMPLE, "[1]")
    path = tmp_path / "locks" / "s1"
    fd = lock.acquire(path)
    token = lock.token_of(fd)
    other = tmp_path / "other"
    lock.release(path, fd, token)
    assert not path.exists()
    fd = lock.acquire(path)
    token = lock.token_of(fd)
    os.close(fd)
    path.unlink()
    path.write_bytes(b"")                                                    # another holder took over: a different file at the path
    new = path.stat()
    spare = os.open(str(other), os.O_CREAT | os.O_WRONLY)
    lock.release(path, spare, token)                                         # the first holder releases late
    assert path.exists() and path.stat().st_mtime_ns == new.st_mtime_ns          # the new holder's lock is untouched


def test_multi_select_must_be_exactly_the_expected_boolean_and_the_old_line_must_be_the_same_element():
    q = _q()
    for odd in ("false", None, 0, "true"):
        assert "multiSelect" in recompute_problem({**q, "multiSelect": odd}, SAMPLE, None)
    assert "multiSelect" in recompute_problem({k: v for k, v in q.items() if k != "multiSelect"}, SAMPLE, None)
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    (dq,) = diff_questions(old, new, _stand(new), ["CAP-01"], None, None, "en")
    foreign = {**dq, "question": dq["question"].replace("OLD CAP-01 Collection", "OLD CAP-02 Collection")}
    assert recompute_problem(foreign, format_intent(new), None) is not None


def test_a_committed_sidecar_that_is_not_utf8_gives_none_not_a_crash(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "x.json").write_bytes(b"\xff\xfe\x00bad")
    _git(tmp_path, "add", "x.json")
    _git(tmp_path, "commit", "-q", "-m", "x")
    from lib.intent_recompute import committed_sidecar
    assert committed_sidecar(tmp_path, "x.json") is None and committed_sidecar(tmp_path, "missing.json") is None
