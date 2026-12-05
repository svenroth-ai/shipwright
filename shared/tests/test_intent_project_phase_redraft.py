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
from lib import intent_confirmation_rule as write_rule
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


def test_an_empty_record_set_and_a_confirmed_non_goal_never_drop_anything(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    assert write_draft._unticked(doc, {"x.jsonl": ""}) == []
    doc["non_goals"][0]["status"] = "confirmed"
    assert write_draft._unticked(doc, {"x.jsonl": ""}) == []


def test_a_tick_one_and_type_other_answer_keeps_the_unticked_non_goal_and_confirm_exits_1_like_f11_would_red(tmp_path, capsys):
    """The real hook records action=edit with NG-02 unselected: confirm must not drop NG-02, and the same problem F11 reds is what confirm reports."""
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    text = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    confirm(root, text, ids=("NG-01", "NG-02"), multi=True, options=("NG-01 delivery", "NG-02 social"), answer="NG-01 delivery, but keep one more", header="Intent: NGs")
    capsys.readouterr()
    code = write_cli.main(["confirm", "--project-root", str(root)])
    out = json.loads(capsys.readouterr().out)
    final = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    files = drops(root)
    assert "NG-02" in [e["id"] for e in parse_intent(final)["non_goals"]] and "NG-02" not in out["dropped"]
    assert out["unresolved"] == write_rule.evaluate(final, files)      # code reports exactly what F11 reds
    assert code == 1 and "NG-02: unticked in the dialog but still in intent.md" in out["unresolved"]


def test_confirm_with_unresolved_problems_leaves_the_file_byte_identical_so_draft_still_works(tmp_path, capsys):
    """Tick one non-goal and type Other: confirm exits 1 WITHOUT writing, so no element froze the file and a re-draft succeeds."""
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    path = root / ic.INTENT_REL
    text = path.read_text(encoding="utf-8")
    confirm(root, text, ids=("INT-01", "NG-01", "NG-02"), multi=True, options=("INT-01", "NG-01 delivery", "NG-02 social"), answer="INT-01, NG-01 delivery, but keep one more", header="Intent: mixed")
    before = path.read_bytes()
    capsys.readouterr()
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 1
    assert path.read_bytes() == before
    (root / "draft.json").write_text(json.dumps(SPEC), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0


def test_a_hand_written_confirmed_without_a_record_makes_confirm_exit_1(tmp_path, capsys):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    path = root / ic.INTENT_REL
    path.write_text(path.read_text(encoding="utf-8").replace("[assumption]", "[confirmed]", 1), encoding="utf-8")
    capsys.readouterr()
    assert write_cli.main(["confirm", "--project-root", str(root)]) == 1
    captured = capsys.readouterr()
    assert "unresolved" in captured.err      # stderr names the count only; the lines are on stdout
    assert "no recorded confirmation" in captured.out


def test_the_refusal_for_an_unreadable_file_that_mentions_confirmed_never_says_delete():
    for broken in ("- CAP-01 A: t. [Confirmed]\nnot an intent file", "CONFIRMED but not parseable"):
        with pytest.raises(ValueError) as caught:
            draft_text(SPEC, broken)
        msg = str(caught.value)
        assert "restore it from git" in msg and "never delete" in msg and "or delete" not in msg


def test_a_deleted_intent_with_spec_rows_present_never_reissues_an_id_the_specs_name(tmp_path):
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)      # spec.md names CAP-01, CAP-02, SCN-01, SCN-02
    (root / ic.INTENT_REL).unlink()
    (root / "draft.json").write_text(json.dumps(SPEC), encoding="utf-8")
    assert write_cli.main(["draft", "--project-root", str(root), "--from-json", str(root / "draft.json")]) == 0
    doc = parse_intent((root / ic.INTENT_REL).read_text(encoding="utf-8"))
    named = {"CAP-01", "CAP-02", "SCN-01", "SCN-02"}
    assert not named & {e["id"] for k in ("capabilities", "scenarios") for e in doc[k]}


def test_a_non_ascii_capability_name_reaches_stdout_as_utf8_bytes_through_a_real_process(tmp_path):
    import subprocess
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS, draft=False)
    spec = {**SPEC, "capabilities": [{"name": "\u9910\u5385 Caf\u00e9", "text": "Order food."}]}
    (root / "draft.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(spec, ensure_ascii=False).encode("utf-8"))      # a BOM too: utf-8-sig
    tool = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "intent_write.py"
    done = subprocess.run([sys.executable, str(tool), "ready", "--project-root", str(root)], capture_output=True, check=False)
    assert done.returncode == 1      # no intent yet
    done = subprocess.run([sys.executable, str(tool), "draft", "--project-root", str(root), "--from-json", str(root / "draft.json")], capture_output=True, check=False)
    assert done.returncode == 0, done.stderr
    done = subprocess.run([sys.executable, str(tool), "ready", "--project-root", str(root)], capture_output=True, check=False, env={**__import__("os").environ, "PYTHONIOENCODING": "cp1252"})
    assert done.returncode == 0, done.stderr
    assert "\u9910\u5385 Caf\u00e9" in json.loads(done.stdout.decode("utf-8"))["capabilities"][0]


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
    out = draft_text(SPEC, old)      # must return text; a KeyError on the missing name would crash the redraft
    assert isinstance(out, str) and out.strip()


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


def test_probe_round_trip_draft_then_the_real_hook_then_confirm_leaves_a_file_f11_accepts(tmp_path, capsys):
    """Confidence probe 1 (producer -> record -> consumer): the real hook records one multi-select accept over the non-NG ids (a shape the real
    builder does not produce: it asks one question per group) and confirm turns exactly those into confirmed, with F11 reddening nothing."""
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    text = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    confirm(root, text, ids=("INT-01", "CAP-01", "CAP-02", "SCN-01", "SCN-02"), multi=True, options=("INT-01", "CAP-01", "CAP-02", "SCN-01", "SCN-02"),
            answer="INT-01, CAP-01, CAP-02, SCN-01, SCN-02", header="Intent: all")
    capsys.readouterr()
    code = write_cli.main(["confirm", "--project-root", str(root)])
    out = json.loads(capsys.readouterr().out)
    final = (root / ic.INTENT_REL).read_text(encoding="utf-8")
    assert write_rule.evaluate(final, drops(root)) == out["unresolved"]
    assert out["unresolved"] == [] and code == 0
    assert set(out["confirmed"]) == {"INT-01", "CAP-01", "CAP-02", "SCN-01", "SCN-02"}


def test_probe_a_bom_and_crlf_intent_file_is_read_by_ready_and_confirm(tmp_path, capsys):
    """Confidence probe 2 (human-edited format): an editor that saved intent.md with a BOM and CRLF must not make the guard fail."""
    root = project(tmp_path, GOOD_ROWS, GOOD_PATHS)
    path = root / ic.INTENT_REL
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    capsys.readouterr()
    assert write_cli.main(["ready", "--project-root", str(root)]) == 0
    write_cli.main(["confirm", "--project-root", str(root)])      # the exit code is about records, not the BOM
    assert "front matter" not in capsys.readouterr().err
