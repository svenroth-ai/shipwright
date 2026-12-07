"""The panel: dossiers, the record, the voices and the resolution (campaign dfp-binding, G12). No test makes a real provider call; a fake transport stands in."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from conversion_panel_helpers import CAND_A, DEFINITION, ID, NOW, T, Fake, Ledger, ask_all, finish, make, reply, repo, verdict, view  # noqa: E402,F401
from lib import conversion_panel as panel  # noqa: E402
from lib import conversion_panel_record as prec  # noqa: E402
from lib import conversion_panel_voices as voices  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC110")


def test_the_unanimous_remove_of_an_eligible_candidate_resolves_to_remove(tmp_path):
    root, d, rec = make(tmp_path)
    assert list(rec["candidates"]) == [ID] and rec["candidates"][ID]["id"] == "T-01" and rec["candidates"][ID]["eligible"]
    ask_all(rec, root, d, Fake())
    counts = finish(rec, root, d)
    assert counts["remove"] == 1 and rec["resolved"][ID]["outcome"] == "remove" and rec["sealed_at"] == NOW
    assert prec.verify(json.loads((d / "panel.json").read_text(encoding="utf-8"))) == []


def test_a_unanimous_remove_does_not_remove_a_test_the_evaluator_refuses(tmp_path):
    root, d, rec = make(tmp_path)
    ask_all(rec, root, d, Fake())
    (root / T / "test_gate.py").unlink()   # the tree changed before the end: the check runs again and says no
    finish(rec, root, d)
    assert rec["resolved"][ID]["outcome"] == "later" and rec["resolved"][ID]["cause"] == "not_eligible"


def test_a_candidate_the_evaluator_refuses_from_the_start_is_never_asked(tmp_path):
    root, d, rec = make(tmp_path, extra={".github/workflows/ci.yml": "run: pytest test_cand_a.py\n"})
    fake = Fake()
    ask_all(rec, root, d, fake)
    assert fake.calls == [] and not rec["candidates"][ID]["eligible"]
    finish(rec, root, d)
    assert rec["resolved"][ID]["cause"] == "not_eligible"


@pytest.mark.parametrize("answers, internal, cause", [
    ({"gpt": reply("keep")}, "remove", "split"),
    ({"gpt": reply("later")}, "remove", "split"),
    ({}, "keep", "split"),
])
def test_a_split_is_later_never_remove(tmp_path, answers, internal, cause):
    root, d, rec = make(tmp_path)
    ask_all(rec, root, d, Fake(**answers), internal=internal)
    finish(rec, root, d)
    assert rec["resolved"][ID]["outcome"] == "later" and rec["resolved"][ID]["cause"] == cause


def test_a_missing_voice_is_later(tmp_path):
    root, d, rec = make(tmp_path)
    ask_all(rec, root, d, Fake(), internal=None)   # the internal voice delivered no reply file
    finish(rec, root, d)
    assert rec["resolved"][ID] == {"id": "T-01", "outcome": "later", "cause": "missing_voice", "needs_promise": False}


@pytest.mark.parametrize("bad", [
    {"status": "success", "feedback": "I think remove.", "route": "openrouter"},
    {"status": "success", "feedback": json.dumps({**verdict(), "extra": 1}), "route": "openrouter"},
    {"status": "success", "feedback": json.dumps({**verdict(), "disposition": "delete"}), "route": "openrouter"},
    {"status": "success", "feedback": json.dumps({**verdict(), "needs_promise": "yes"}), "route": "openrouter"},
    {"status": "error", "reason": "timeout"},
    {"status": "success", "feedback": json.dumps(verdict()), "route": "openrouter", "model": "anthropic/claude-opus-5-5"},
])
def test_an_off_schema_late_refused_or_wrong_model_voice_is_later_and_never_decides(tmp_path, bad):
    root, d, rec = make(tmp_path)
    ask_all(rec, root, d, Fake(glm=bad))
    finish(rec, root, d)
    assert rec["resolved"][ID]["outcome"] == "later" and rec["resolved"][ID]["cause"] == "missing_voice"
    glm = next(a for a in rec["answers"] if a["voice"] == "glm")
    assert glm["verdict"] is None and glm["cause"] in ("off_schema", "error", "refused")


def test_a_voice_that_answers_after_the_deadline_is_late(tmp_path, monkeypatch):
    root, d, rec = make(tmp_path)
    ticks = iter([0.0, 999.0])
    monkeypatch.setattr(voices.time, "monotonic", lambda: next(ticks))
    by = panel.dossiers(DEFINITION, view(root), rec)
    entry = voices.ask_external(rec, Ledger(d / "l.json", 5), voice="glm", test=ID, dossier=by[ID], transport=Fake(), now=lambda: NOW, deadline=10)
    assert entry["cause"] == "late" and entry["verdict"] is None


def test_a_secret_in_a_test_source_or_in_the_criteria_text_is_never_sent(tmp_path):
    key = "AKIA" + "B" * 16
    leaky = CAND_A.replace("assert lonely.lonely() == 2", f"assert lonely.lonely() == 2\n    token = '{key}'")
    root, d, rec = make(tmp_path, {"test_cand_a.py": leaky})
    fake = Fake()
    ask_all(rec, root, d, fake)
    assert fake.calls == [] and "cloud or api key" in rec["candidates"][ID]["screen"]
    finish(rec, root, d)
    assert rec["resolved"][ID]["cause"] == "screen"
    spec = ".shipwright/planning/01-adopted/spec.md"
    from conversion_binding_helpers import SPEC
    tmp2 = tmp_path / "two"
    tmp2.mkdir()
    root2, d2, rec2 = make(tmp2, extra={spec: SPEC.replace("then c.", "then c, contact me@example.org.")})
    fake2 = Fake()
    ask_all(rec2, root2, d2, fake2)
    assert fake2.calls == [] and "email address" in rec2["candidates"][ID]["screen"]


def test_the_budget_is_reserved_before_each_call_and_an_exhausted_budget_is_later(tmp_path):
    root, d, rec = make(tmp_path)
    fake = Fake()
    ledger = ask_all(rec, root, d, fake, budget=1)
    assert len(fake.calls) == 1 and ledger.used == 1
    finish(rec, root, d)
    assert rec["resolved"][ID]["cause"] == "over_budget"


def test_a_crash_between_the_dispatch_and_the_record_is_never_sent_again(tmp_path):
    root, d, rec = make(tmp_path)
    by = panel.dossiers(DEFINITION, view(root), rec)
    ledger = Ledger(d / "ledger.json", 5)
    assert ledger.reserve("glm", ID, rec["candidates"][ID]["dossier"], NOW) == "ok"   # the reservation reached the disk, the answer never did
    fake = Fake()
    again = Ledger(d / "ledger.json", 5)   # a fresh worktree reads the committed ledger
    panel.external(rec, by, ledger=again, transport=fake, authorized={"confirmed_by": "op", "call_budget": 5}, why="", now=lambda: NOW)
    assert [c[0] for c in fake.calls] == ["gpt"]   # glm is not asked again
    assert next(a for a in rec["answers"] if a["voice"] == "glm")["cause"] == "missing"


def test_without_an_authorization_no_call_is_made_and_every_candidate_is_later(tmp_path):
    root, d, rec = make(tmp_path)
    fake = Fake()
    by = panel.dossiers(DEFINITION, view(root), rec)
    panel.external(rec, by, ledger=Ledger(d / "l.json", 0), transport=fake, authorized=None, why="not committed on origin/main", now=lambda: NOW)
    finish(rec, root, d)
    assert fake.calls == [] and rec["resolved"][ID]["cause"] == "authorization_off" and rec["authorization"]["on"] is False


def test_an_interrupted_panel_keeps_its_record_and_asks_no_voice_twice(tmp_path):
    root, d, rec = make(tmp_path)
    by = panel.dossiers(DEFINITION, view(root), rec)
    fake = Fake()
    panel.external(rec, by, ledger=Ledger(d / "l.json", 9), transport=fake, authorized={"confirmed_by": "op", "call_budget": 9}, why="", now=lambda: NOW)
    panel.save(d / "panel.json", rec)
    again, created = panel.prepare(DEFINITION, view(root), d / "panel.json", tree_commit="c1", now=lambda: NOW)   # the unit ran again after a crash
    assert not created and len(again["answers"]) == 2
    fake2 = Fake()
    panel.external(again, panel.dossiers(DEFINITION, view(root), again), ledger=Ledger(d / "l.json", 9), transport=fake2,
                   authorized={"confirmed_by": "op", "call_budget": 9}, why="", now=lambda: NOW)
    assert fake2.calls == []
    with pytest.raises(ValueError, match="another commit"):
        panel.prepare(DEFINITION, view(root), d / "panel.json", tree_commit="c2")


def test_a_sealed_record_cannot_be_prepared_again(tmp_path):
    root, d, rec = make(tmp_path)
    finish(rec, root, d)
    with pytest.raises(ValueError, match="sealed"):
        panel.prepare(DEFINITION, view(root), d / "panel.json", tree_commit="c1")


def test_a_dossier_that_no_longer_matches_the_recorded_hash_is_refused(tmp_path):
    root, d, rec = make(tmp_path)
    (root / T / "test_cand_a.py").write_text(CAND_A + "\n# edited\n", encoding="utf-8")
    assert panel.dossiers(DEFINITION, view(root), rec)   # a comment outside the test does not change its source
    (root / T / "test_cand_a.py").write_text(CAND_A.replace("== 2", "== 3"), encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the recorded"):
        panel.dossiers(DEFINITION, view(root), rec)


def test_a_kept_test_that_needs_a_promise_becomes_one_finding_and_nothing_else_does(tmp_path):
    root, d, rec = make(tmp_path)
    (root / DEFINITION["findings_file"]).parent.mkdir(parents=True, exist_ok=True)
    (root / DEFINITION["findings_file"]).write_text("# Findings\n\n- **F-03: an older finding**\nDisposition: F-03: accepted\n", encoding="utf-8")
    ask_all(rec, root, d, Fake(gpt=reply("keep", needs=True), glm=reply("keep")), internal="keep")
    finish(rec, root, d)
    text = (root / DEFINITION["findings_file"]).read_text(encoding="utf-8")
    assert rec["resolved"][ID]["outcome"] == "keep" and rec["resolved"][ID]["needs_promise"] and "- **F-04: Panel T-01" in text
    assert rec["findings"] == [{"id": "F-04", "test": ID}]
    root2, d2, rec2 = make(tmp_path / "x")
    ask_all(rec2, root2, d2, Fake(gpt=reply("keep"), glm=reply("keep")), internal="keep")
    finish(rec2, root2, d2)
    assert rec2["findings"] == []   # a plain keep asks the operator nothing


def test_an_orphan_is_never_a_candidate(tmp_path):
    _root, _d, rec = make(tmp_path, orphans=[ID])
    assert rec["candidates"] == {}
