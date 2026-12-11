"""Gate 1 and the panel record: the section, "panel not run", a campaign from before the panel, the check code and the decisions file (campaign dfp-binding, G12)."""

from __future__ import annotations

import json

import pytest

from lib import conversion_decisions as cd
from lib import conversion_panel_record as prec
from lib.conversion_gate1_text import plain_language_problems
from shared.tests.test_conversion_report import T0, make_repo, report, run

pytestmark = pytest.mark.covers("FR-01.27/AC110")
STAMP = ".shipwright/planning/iterate/campaigns/dfp-acme/panel_version.json"
NOW = "2026-12-06T10:00:00+00:00"
TEST = "plugins/acme/tests/test_x.py::test_x"


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path)


def _stamp(repo) -> None:
    (repo / STAMP).parent.mkdir(parents=True, exist_ok=True)
    (repo / STAMP).write_text('{"panel_version": 1}\n', encoding="utf-8")


def _record(repo, outcome: str = "remove", cause: str | None = None, **auth) -> dict:
    cands = {TEST: {"dossier": "d" * 64, "source_digest": "s" * 64, "eligible": True, "eligibility": [], "screen": []}}
    rec = prec.new_record("acme", "c1", cands, NOW)
    rec["authorization"] = {"on": True, "why": "", "confirmed_by": "the operator", "call_budget": 6, **auth}
    for v in prec.VOICES:
        prec.add_answer(rec, voice=v, test=TEST, dossier="d" * 64, at=NOW, verdict={"disposition": "remove", "reason": "r", "needs_promise": False})
    rec["resolved"] = {TEST: {"id": "T-01", "outcome": outcome, "cause": cause, "needs_promise": False}}
    prec.seal(rec, NOW)
    (repo / T0 / "panel.json").write_text(json.dumps(rec), encoding="utf-8")
    return rec


def _code(text: str) -> str:
    return text.split("Check code of this document: `")[1].split("`")[0]


def test_the_marker_and_file_names_are_the_ones_init_and_the_panel_write():
    assert report.PANEL_MARKER == "panel_version.json" and report.PANEL_FILE == "panel.json"


def test_a_campaign_from_before_the_panel_says_so_and_proposes_no_removal(repo):
    rc, text, err = run(repo, "gate1")
    assert rc == 0, err
    assert "## 7a. The panel for tests no rule places" in text and "did not exist when this campaign started" in text and plain_language_problems(text) == []


def test_a_stamped_campaign_without_a_record_renders_panel_not_run(repo):
    _stamp(repo)
    rc, text, err = run(repo, "gate1")
    assert rc == 0, err
    assert "The panel was not run" in text and "no test is proposed for removal" in text and plain_language_problems(text) == []


def test_a_record_is_shown_with_its_counts_and_causes_after_the_weight_section(repo):
    _stamp(repo)
    _record(repo, "later", "split")
    rc, text, err = run(repo, "gate1")
    assert rc == 0, err
    assert text.index("## 7. Weight without a promise") < text.index("## 7a. The panel") < text.index("## 8. Model runs")
    assert "1 test(s) were put to the panel" in text and "the three reviewers did not all say remove or all say keep" in text and "allowed by the operator, at most 6 calls" in text
    assert plain_language_problems(text) == []


def test_removal_proposals_and_the_authorization_off_wording(repo):
    _record(repo, "remove")
    assert "Proposed for removal: T-01 (" + TEST + ")" in run(repo, "gate1")[1]
    _record(repo, "later", "authorization_off", on=False, why="not committed on origin/main", confirmed_by=None)
    text = run(repo, "gate1")[1]
    assert "Outside reviewers: off (not committed on origin/main)" in text and "no recorded permission" in text


def test_the_record_joins_the_check_code_so_an_edit_after_the_merge_fails_the_decisions(repo):
    _stamp(repo)
    rec = _record(repo)
    code = _code(run(repo, "gate1", "--template")[1])
    answers = json.loads((repo / T0 / "decisions.json").read_text(encoding="utf-8"))
    assert answers["t0_fingerprint"] == code
    rec["plugin"] = "edited"   # the record is edited after the panel merged (still sound, so only the check code can tell)
    (repo / T0 / "panel.json").write_text(json.dumps(rec), encoding="utf-8")
    assert _code(run(repo, "gate1")[1]) != code
    filled = {**answers, "approvals": dict.fromkeys(cd.APPROVALS, "yes"), "findings": dict.fromkeys(answers["findings"], "later")}
    for w in filled["weight"].values():
        w.update(action="keep", intent="later")
    (repo / "mine.json").write_text(json.dumps(filled), encoding="utf-8")
    rc, _o, err = run(repo, "decisions", "--file", str(repo / "mine.json"))
    assert rc == 1 and "check code" in _o + err


def test_an_unsound_record_is_unusable_not_rendered(repo):
    rec = _record(repo)
    rec["answers"].append(dict(rec["answers"][0]))   # one voice twice
    (repo / T0 / "panel.json").write_text(json.dumps(rec), encoding="utf-8")
    rc, text, err = run(repo, "gate1")
    assert rc == 2 and text == "" and "not a sound panel record" in err


def test_the_decisions_file_holds_no_test_rows(repo):
    rc, _t, _e = run(repo, "gate1", "--template")
    data = json.loads((repo / T0 / "decisions.json").read_text(encoding="utf-8"))
    rows = cd.weight_rows(json.loads((repo / T0 / "weight.json").read_text(encoding="utf-8")))
    assert rc == 0 and not any(TEST in json.dumps(v) for v in data["weight"].values())
    bad = {**data, "tests": {"T-01": "remove"}}
    assert any("unknown top-level field" in p and "tests" in p for p in cd.validate(bad, "acme", list(data["findings"]), rows))
    assert cd.weight_rows({"entries": [{"id": "x", "kind": "test", "name": "n", "source": "s", "weight_without_promise": True, "removable": True}]}) == []   # a test never becomes a row
    with pytest.raises(ValueError, match="kind bogus"):
        cd.weight_rows({"entries": [{"id": "y", "kind": "bogus"}]})

def test_an_unsealed_record_is_unusable_gate_one_renders_after_the_panel_finished(repo):
    rec = _record(repo)
    rec.pop("sealed_at")
    (repo / T0 / "panel.json").write_text(json.dumps(rec), encoding="utf-8")
    rc, text, err = run(repo, "gate1")
    assert rc == 2 and text == "" and "not sealed" in err

def test_a_record_of_a_panel_that_ended_without_a_merge_is_not_read(repo):
    _stamp(repo)
    _record(repo, "remove")
    (repo / ".shipwright" / "loop_state.json").write_text(json.dumps({"units": [{"id": "T0", "status": "merged"}, {"id": "Tq", "status": "failed"}]}), encoding="utf-8")
    rc, text, err = run(repo, "gate1")
    assert rc == 0, err
    assert "The panel was not run" in text and "1 test(s) were put to the panel" not in text
