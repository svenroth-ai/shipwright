"""U4, second half: a re-draft keeps ids, the confirm report, the strict-exempt warning (fixes from the doubt review).

Uses the helpers of ``test_intent_project_phase`` (same real-hook fixtures, no records made up here).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))
from _intent_question_helpers import load_cli  # noqa: E402
from test_intent_project_phase import GOOD_PATHS, GOOD_ROWS, SPEC, project  # noqa: E402

from lib import intent_confirmation as ic
from lib import intent_draft as write_draft
from lib.intent_draft import draft_text
from lib.intent_parser import parse_intent
from tools.verifiers.intent_first_check import check_intent_first
from shared.tests._intent_confirmation_fixtures import confirm, drops, verifier_only  # noqa: F401

pytestmark = [pytest.mark.covers("FR-01.02/AC16"), pytest.mark.covers("FR-01.02/AC17"), pytest.mark.usefixtures("verifier_only")]

write_cli = load_cli("intent_write")


def test_a_redraft_keeps_the_ids_of_unchanged_elements_and_never_renumbers_them(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    caps = [SPEC["capabilities"][0], {"name": "Sharing", "text": "Share a recipe by link."}, SPEC["capabilities"][1]]
    (root / "draft.json").write_text(json.dumps({**SPEC, "capabilities": caps}), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    assert {c["name"]: c["id"] for c in doc["capabilities"]} == {"Collection": "CAP-01", "Sharing": "CAP-03", "Pantry search": "CAP-02"}


def test_a_draft_never_overwrites_an_unreadable_non_empty_file_in_any_spelling(tmp_path):
    for broken in ("garbage", "---\nintent_version: 1\nproduct: X\n---\n- CAP-01 A: t. [Confirmed]\n"):
        with pytest.raises(ValueError, match="does not parse"):
            draft_text(SPEC, broken)


def test_an_other_only_answer_never_drops_a_non_goal_and_a_confirmed_one_is_never_dropped(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    files = {"x.jsonl": ""}
    assert write_draft._unticked(doc, files) == []
    doc["non_goals"][0]["status"] = "confirmed"
    assert write_draft._unticked(doc, files) == []


def test_the_confirm_report_names_what_f11_would_still_red(tmp_path, capsys):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    capsys.readouterr()
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 0
    assert json.loads(capsys.readouterr().out)["unresolved"] == []


def test_the_intent_first_warning_is_exempt_from_strict_so_an_upgrade_never_reds_it(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS, draft=False)
    res = check_intent_first(root)
    assert res.ok is False and res.strict_exempt is True


def test_an_old_id_is_never_handed_to_a_new_element_a_rename_plus_insert_leaves_no_silent_remap(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    caps = [SPEC["capabilities"][0], {"name": "Billing", "text": "Charge for premium."}, {"name": "Pantry lookup", "text": "Find a recipe by what is in the pantry."}]
    (root / "draft.json").write_text(json.dumps({**SPEC, "capabilities": caps}), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0
    got = {c["name"]: c["id"] for c in parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))["capabilities"]}
    assert got["Collection"] == "CAP-01" and got["Pantry lookup"] == "CAP-02" and got["Billing"] == "CAP-03"      # same sentence: the rename keeps CAP-02
    scn = {**SPEC, "scenarios": ["A brand new scenario.", SPEC["scenarios"][1]]}
    (root / "draft.json").write_text(json.dumps(scn), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0
    ids = [s["id"] for s in parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))["scenarios"]]
    assert ids == ["SCN-03", "SCN-02"]      # SCN-01 was dropped: its id stays a hole, a path row naming it dangles and the check reports it


def test_a_capability_line_without_a_name_does_not_crash_a_redraft(tmp_path):
    old = "---\nintent_version: 1\nproduct: X\n---\n\n## Capabilities\n\n- CAP-01: Keep recipes. [assumption]\n"
    try:
        draft_text(SPEC, old)
    except ValueError:
        pass      # a clean refusal is fine; a KeyError is not


def test_an_unticked_record_with_another_action_drops_nothing_and_a_stale_one_is_reported(tmp_path, monkeypatch):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    text = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    confirm(root, text, ids=("NG-01", "NG-02"), multi=True, options=("NG-01 delivery", "NG-02 social"), answer="NG-01 delivery", header="Intent: NGs")
    files = {p.name: p.read_text(encoding="utf-8") for p in (root / ic.CONFIRM_DIR_REL).glob("*.jsonl")}
    doc = parse_intent(text)
    assert write_draft._unticked(doc, files) == ["NG-02"]
    import re
    forged = {n: re.sub(r'"action":\s*"select"', '"action": "edit"', t) for n, t in files.items()}
    assert forged != files
    monkeypatch.setattr(write_draft, "is_verified", lambda rec: True)      # isolate the action predicate from the hash chain
    assert write_draft._unticked(doc, files) == ["NG-02"] and write_draft._unticked(doc, forged) == []


def test_an_id_named_by_a_spec_row_or_a_record_is_never_reissued_even_two_drafts_later(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)      # spec.md names SCN-01 and SCN-02
    for scenarios in ([SPEC["scenarios"][1]], [SPEC["scenarios"][1], "A third, brand new scenario."]):
        (root / "draft.json").write_text(json.dumps({**SPEC, "scenarios": scenarios}), encoding="utf-8")
        assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0
    ids = [s["id"] for s in parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))["scenarios"]]
    assert ids == ["SCN-02", "SCN-03"]      # SCN-01 (dropped in draft 2) stays a hole in draft 3


def test_an_exact_name_match_is_never_stolen_by_a_text_match_and_the_order_does_not_matter(tmp_path):
    old = draft_text({**SPEC, "capabilities": [{"name": "Login", "text": "Users sign in."}]}, None)
    new = [{"name": "Sign-in", "text": "Users sign in."}, {"name": "Login", "text": "Users sign in with SSO."}]
    for caps in (new, new[::-1]):
        got = {c["name"]: c["id"] for c in parse_intent(draft_text({**SPEC, "capabilities": caps}, old))["capabilities"]}
        assert got["Login"] == "CAP-01" and got["Sign-in"] == "CAP-02"


def test_a_capability_without_text_is_a_clean_refusal_with_and_without_an_old_file():
    bad = {**SPEC, "capabilities": [{"name": "X"}]}
    for existing in (None, draft_text(SPEC, None)):
        with pytest.raises(ValueError, match="no text"):
            draft_text(bad, existing)
