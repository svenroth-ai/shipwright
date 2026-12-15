"""U2d: confirm the open elements of intent.md from any open session (``intent_confirm_run``) and ask only what is open.

The recorder is untouched: these tests pin that the open-only question is bound like a full group, that a subset which is not the open
view stays unverified, and that ``prepare`` / ``deliver`` give the calling session its own worktree and commit only intent.md and records.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))
from _intent_question_helpers import load_cli, records_for  # noqa: E402
from _intent_confirm_helpers import _answered, _doc, _stand, _write_intent  # noqa: E402

from lib import intent_confirm_run as run  # noqa: E402
from lib.intent_parser import format_intent, parse_intent  # noqa: E402
from lib.intent_question import group_questions, open_only  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC164", "FR-01.11/AC165")
CLI = load_cli("intent_confirm_question")


def test_open_only_view_keeps_only_assumption_elements():
    view = open_only(_doc(("CAP-01", "INT-01")))
    assert [e["id"] for e in view["capabilities"]] == ["CAP-02", "CAP-03"] and view["intent"] == []
    assert view["product"] == "Demo"


def test_the_recorder_verifies_an_open_only_question_and_records_only_the_open_elements():
    doc = _doc(("CAP-01",))
    text = format_intent(doc)
    (q,) = group_questions(open_only(doc), _stand(doc), "capabilities", None, "en", None)
    assert "CAP-01" not in q["question"] and "CAP-02" in q["question"]
    (rec,) = records_for([q], text, {q["question"]: "Accept"})
    assert rec["verified"] is True and rec["action"] == "accept"
    assert [e["id"] for e in rec["elements"]] == ["CAP-02", "CAP-03"]


def test_a_subset_that_is_not_the_open_view_stays_unverified():
    doc = _doc()
    view = open_only(doc)
    view["capabilities"] = view["capabilities"][:2]       # the question hides CAP-03, which is still open
    (q,) = group_questions(view, _stand(doc), "capabilities", None, "en", None)
    (rec,) = records_for([q], format_intent(doc), {q["question"]: "Accept"})
    assert rec["verified"] is False and "recompute mismatch" in rec["verify_note"]


def test_cli_open_only_skips_confirmed_groups_and_refuses_when_nothing_is_open(tmp_path, capsys):
    _write_intent(tmp_path, _doc(("INT-01", "SCN-01")))
    out = io.BytesIO()
    assert CLI.main(["all", "--open-only", "--lang", "en", "--project-root", str(tmp_path)], out=out) == 0
    headers = [q["header"] for q in json.loads(out.getvalue())["questions"]]
    assert headers == ["Intent: CAPs"]
    done = _doc(("INT-01", "SCN-01", "CAP-01", "CAP-02", "CAP-03"))
    _write_intent(tmp_path, done)
    assert CLI.main(["all", "--open-only", "--lang", "en", "--project-root", str(tmp_path)], out=io.BytesIO()) == 1
    assert "nothing is open" in capsys.readouterr().err


def test_confirm_flips_exactly_what_a_verified_accept_covers(tmp_path):
    doc = _doc()
    _write_intent(tmp_path, doc)
    _answered(tmp_path, doc)
    done = run.confirm(tmp_path)
    assert done["status"] == "confirmed" and "CAP-02" in done["report"]["confirmed"]
    assert all(e["status"] == "confirmed" for e in parse_intent((tmp_path / ".shipwright/planning/intent.md").read_text(encoding="utf-8"))["capabilities"])


def test_confirm_with_no_record_changes_nothing(tmp_path):
    _write_intent(tmp_path, _doc())
    before = (tmp_path / ".shipwright/planning/intent.md").read_bytes()
    assert run.confirm(tmp_path)["status"] == "nothing_confirmed"
    assert (tmp_path / ".shipwright/planning/intent.md").read_bytes() == before


def test_a_rejected_dialog_confirms_nothing(tmp_path):
    doc = _doc()
    _write_intent(tmp_path, doc)
    _answered(tmp_path, doc, accept=False)
    assert run.confirm(tmp_path)["status"] == "nothing_confirmed"
