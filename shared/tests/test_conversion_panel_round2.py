"""The panel after the first review round (campaign dfp-binding, G12): resume with a moving HEAD, no override of the permission, answers kept on a crash, a changed text, an edited outcome."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_panel_helpers import CAND_A, DEFINITION, ID, NOW, T, Fake, Ledger, ask_all, finish, make, view  # noqa: E402
from lib import conversion_panel as panel  # noqa: E402
from lib import conversion_panel_record as prec  # noqa: E402
from test_conversion_panel_cli import AUTH, T0, reply_name, git, grant, project, record, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC110")


def test_a_rerun_of_prepare_after_a_ledger_commit_keeps_the_record(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    before = record(root)
    fake = Fake()
    assert run(root, "external", transport=fake)[0] == 0   # commits the ledger before each call: HEAD moves
    assert git(root, "log", "--format=%s").count("reserve call") == 2
    assert run(root, "prepare")[0] == 0 and record(root)["tree_commit"] == before["tree_commit"] and len(record(root)["answers"]) == 2


def test_the_permission_cannot_be_pointed_at_another_ref_from_the_command_line(tmp_path):
    root = project(tmp_path, None)
    (root / AUTH).write_text(json.dumps(grant()), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "grant myself")
    with pytest.raises(SystemExit):
        run(root, "external", "--auth-ref", "HEAD")


def test_an_answer_is_on_disk_before_the_next_call(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    calls = []

    def crash_on_second(voice, system, user):
        calls.append(voice)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return Fake()(voice, system, user)
    with pytest.raises(KeyboardInterrupt):
        run(root, "external", transport=crash_on_second, commit_ledger=False)
    kept = [a for a in record(root)["answers"] if a["voice"] == calls[0]]
    assert len(kept) == 1 and kept[0]["verdict"] is not None   # the first, paid answer survived the crash


def test_a_refused_reservation_commit_fails_the_command_and_sends_nothing(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    hook = root / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)   # git runs a hook only when it is executable (Linux)
    fake = Fake()
    assert run(root, "external", transport=fake)[0] == 2 and fake.calls == []


def test_a_text_that_changed_after_the_voices_answered_is_later(tmp_path):
    root, d, rec = make(tmp_path)
    ask_all(rec, root, d, Fake())
    (root / T / "test_cand_a.py").write_text(CAND_A.replace("== 2", "== 2  # still eligible\n    assert lonely.lonely() != 3"), encoding="utf-8")
    finish(rec, root, d)
    assert rec["resolved"][ID]["outcome"] == "later" and rec["resolved"][ID]["cause"] == "not_eligible"


def test_a_stored_remove_without_three_remove_votes_fails_the_record_check(tmp_path):
    root, d, rec = make(tmp_path)
    ask_all(rec, root, d, Fake(), internal="keep")
    finish(rec, root, d)
    sealed = json.loads((d / "panel.json").read_text(encoding="utf-8"))
    assert prec.verify(sealed) == []
    sealed["resolved"][ID]["outcome"] = "remove"   # an edit that leaves every vote alone
    assert any("without three remove votes" in p for p in prec.verify(sealed))


def test_the_internal_command_refuses_replies_for_a_tree_that_changed(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    rep = root / "replies"
    rep.mkdir()
    (rep / reply_name(root)).write_text(json.dumps({"disposition": "remove", "reason": "r", "needs_promise": False}), encoding="utf-8")
    (root / "plugins/acme/tests/test_cand_a.py").write_text("def test_alone_a():\n    assert True\n", encoding="utf-8")
    assert run(root, "internal", "--replies", str(rep))[0] == 2 and record(root)["answers"] == []


def test_a_dossier_already_answered_by_the_internal_voice_is_not_written_again(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    rep = root / "replies"
    rep.mkdir()
    (rep / reply_name(root)).write_text(json.dumps({"disposition": "keep", "reason": "r", "needs_promise": False}), encoding="utf-8")
    assert run(root, "internal", "--replies", str(rep))[0] == 0
    assert run(root, "dossiers", "--out", str(root / "scratch"))[0] == 0 and not (root / "scratch" / (reply_name(root)[:-5] + ".prompt.txt")).exists()


def test_one_reservation_pays_for_one_dispatch_even_when_the_first_gpt_route_fails(monkeypatch):
    from lib import conversion_panel_voices as voices
    from lib import external_review_default_legs as legs
    sent = []
    monkeypatch.setattr(legs, "is_codex_available", lambda: (True, ""))
    monkeypatch.setattr(legs, "review_codex", lambda *a, **k: sent.append("codex") or {"status": "error", "reason": "x"})
    monkeypatch.setattr(legs, "review_openrouter", lambda *a, **k: sent.append("openrouter") or {"status": "success", "feedback": "{}"})
    send = voices.default_transport({}, {"gpt": ["codex", "openrouter"], "glm": ["openrouter"]})
    reply = send("gpt", "s", "u")
    assert sent == ["codex"] and reply["status"] == "error" and reply["route"] == "codex"


def test_an_unrefreshable_main_branch_turns_the_outside_voices_off_when_a_remote_exists(tmp_path):
    root = project(tmp_path, grant())
    git(root, "remote", "add", "origin", str(tmp_path / "no-such-remote.git"))
    fake = Fake()
    assert run(root, "prepare")[0] == 0
    rc, out, _ = run(root, "external", transport=fake)
    assert rc == 0 and fake.calls == [] and "could not be refreshed" in out

def test_a_stored_keep_or_needs_promise_or_a_foreign_row_that_the_votes_do_not_give_fails_the_check(tmp_path):
    root, d, rec = make(tmp_path)
    ask_all(rec, root, d, Fake(), internal="keep")
    finish(rec, root, d)
    sealed = json.loads((d / "panel.json").read_text(encoding="utf-8"))
    sealed["resolved"][ID].update(outcome="keep")
    assert any("without three keep votes" in p for p in prec.verify(sealed))
    sealed["resolved"][ID].update(outcome="later", needs_promise=True)
    assert any("does not follow from its votes" in p for p in prec.verify(sealed))
    sealed["resolved"]["x::y"] = {"id": "T-09", "outcome": "later", "cause": "split", "needs_promise": False}
    assert any("names no candidate" in p for p in prec.verify(sealed))


def test_a_reply_that_names_a_claude_model_is_refused_on_the_codex_route_too(tmp_path):
    root, d, rec = make(tmp_path)
    by = panel.dossiers(DEFINITION, view(root), rec)
    bad = {"status": "success", "feedback": json.dumps({"disposition": "remove", "reason": "r", "needs_promise": False}), "route": "codex", "model": "anthropic/claude-opus-5-5"}
    from lib import conversion_panel_voices as voices
    entry = voices.ask_external(rec, Ledger(d / "l.json", 5), voice="gpt", test=ID, dossier=by[ID], transport=lambda *a: bad, now=lambda: NOW)
    assert entry["verdict"] is None and entry["cause"] == "refused"

def test_the_checker_finds_an_outside_answer_without_a_ledger_reservation_and_a_verdict_with_outside_voices_off(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0 and run(root, "external", transport=Fake(), commit_ledger=False)[0] == 0
    assert run(root, "check")[0] == 0
    (root / T0 / "panel_ledger.json").write_text("[]", encoding="utf-8")   # a ledger that shrank: the answers lost their reservations
    rc, out, _ = run(root, "check")
    assert rc == 1 and "no reservation in the ledger" in out
    rec = record(root)
    rec["authorization"]["on"] = False
    rec["resolved"] = {ID: {"id": "T-01", "outcome": "remove", "cause": None, "needs_promise": False}}
    assert any("outside voices were off" in p for p in prec.verify(rec))


def test_a_reply_made_for_another_dossier_is_never_taken(tmp_path):
    root = project(tmp_path, grant())
    assert run(root, "prepare")[0] == 0
    rep = root / "replies"
    rep.mkdir()
    (rep / "T-01.json").write_text(json.dumps({"disposition": "remove", "reason": "r", "needs_promise": False}), encoding="utf-8")   # the old name, no dossier in it
    (rep / ("T-01." + "0" * 16 + ".json")).write_text(json.dumps({"disposition": "remove", "reason": "r", "needs_promise": False}), encoding="utf-8")
    assert run(root, "internal", "--replies", str(rep))[0] == 0
    answer = record(root)["answers"][0]
    assert answer["voice"] == "internal" and answer["verdict"] is None and answer["cause"] == "missing"


def test_a_conditionally_skipped_test_does_not_keep_a_module_tested(tmp_path):
    from conversion_panel_helpers import repo
    from lib import conversion_eligibility as elig
    skipped = 'import sys\nimport pytest\n\n\n@pytest.mark.skipif(sys.platform == "win32", reason="x")\ndef test_gate():\n    import lonely\n    assert lonely.lonely() == 2\n    assert "promised.py"\n'
    root = repo(tmp_path, extra={f"{T}/test_gate.py": skipped})
    got = elig.evaluate(DEFINITION, view(root))["candidates"]
    assert not got[ID]["eligible"] and any("last test of lonely.py" in r for r in got[ID]["reasons"])
