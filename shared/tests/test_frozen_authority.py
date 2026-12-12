"""Frozen-file authority: the pure rules of ``lib/frozen_authority`` (the git-reading gate is tested in test_frozen_authority_gate.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
for _p in (str(_HERE), str(_HERE.parent / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib import frozen_authority as fa  # noqa: E402
from frozen_authority_support import BRIEF, BRIEF_TEXT, GUARD, HELPER, PROSE, RUN, TRACE, d  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC108")


def problems(delta, changed=(), base=BRIEF_TEXT, records=(), unit="", unattended=False):
    return fa.delta_problems(delta, run_id=RUN, changed_paths=list(changed), ac_records=list(records), unit=unit, unattended=unattended,
                             read_base=lambda p: base if p == BRIEF else None)


def test_classify_by_path_and_by_what_else_moves():
    assert fa.classify(PROSE, [PROSE]) == "prose"
    assert fa.classify(PROSE, [PROSE, TRACE]) == "behaviour"  # a trace moves with it: the prose is no longer text only
    assert fa.classify(HELPER, []) == "behaviour"
    pin = "plugins/shipwright-changelog/tests/golden/pinned_prose/SKILL.md.pin"
    assert fa.classify(pin, [pin]) == "behaviour"                                       # the pins are the replay's oracle, not prose
    other_plugin_trace = "plugins/shipwright-other/tests/golden/S1.trace.json"
    assert fa.classify(PROSE, [PROSE, other_plugin_trace]) == "prose"                    # another plugin's trace does not move this prose
    for g in ("conftest.py", "plugins/shipwright-changelog/pyproject.toml", "plugins/shipwright-changelog/tests/golden/conftest.py",
              "plugins/shipwright-changelog/tests/golden/test_scenario_index.py"):
        assert fa.classify(g, []) == "guard", g                                          # what decides whether the freeze test runs at all
    for g in (GUARD, "shared/testkit/golden_lock.py", "x/golden.lock.json", "x/approved_deltas.json", "shared/testkit/golden_trace.py"):
        assert fa.classify(g, []) == "guard"


def test_a_new_delta_without_authority_or_with_an_unknown_kind_is_refused():
    assert "needs authority" in problems(d(PROSE))[0]
    assert "needs authority" in problems(d(PROSE, "trust_me"))[0]
    assert "needs authority" in problems(d(PROSE, "iterate", ref=" "))[0]


@pytest.mark.parametrize("path,kind,ref,changed,ok", [
    (PROSE, "iterate", RUN, [PROSE], True),
    (PROSE, "iterate", "other-run", [PROSE], False),
    (PROSE, "iterate", RUN, [PROSE, TRACE], False),   # prose that travels with a trace move needs a decision
    (HELPER, "iterate", RUN, [HELPER], False),          # a run does not authorise its own behaviour change
])
def test_kind_iterate_only_covers_prose_that_moves_nothing(path, kind, ref, changed, ok):
    assert (problems(d(path, kind, ref), changed) == []) is ok


def test_the_guard_is_never_automatic_and_a_chat_reason_is_the_only_way():
    for kind in ("iterate", "brief_decision", "iterate_confirmation"):
        assert "never automatic" in problems(d(GUARD, kind, "FC-1", cites=["F-01"]))[0]
    assert "never automatic" in problems(d(GUARD, "chat"))[0]
    assert problems(d(GUARD, "chat", reason="Sven, 2026-12-06: approved")) == []


def test_a_changed_guard_file_needs_its_own_chat_entry_even_without_a_hash_entry():
    assert "no operator entry" in fa.guard_problems(["x/golden.lock.json"], [])[0]
    assert fa.guard_problems(["x/golden.lock.json"], [d("x/golden.lock.json", "chat", reason="Sven: re-pin approved")]) == []
    assert fa.guard_problems(["x/golden.lock.json"], [d("x/golden.lock.json", "chat")]) != []              # a chat entry without a reason is no cover
    assert fa.guard_problems(["x/golden.lock.json"], [d("x/other.json", "chat", reason="r")]) != []         # and it covers only its own path
    assert fa.guard_problems([], []) == []


def test_chat_is_an_exception_that_needs_a_reason():
    assert "needs a reason" in problems(d(HELPER, "chat"))[0]
    assert problems(d(HELPER, "chat", reason="Sven said so")) == []


def test_brief_decision_resolves_against_the_base_commit():
    ok = d(HELPER, "brief_decision", f"{BRIEF}#FC-1")
    assert problems(ok, unit="A1a") == []
    assert "not on the base commit" in problems(ok, base=None)[0]
    assert "not a row" in problems(d(HELPER, "brief_decision", f"{BRIEF}#FC-9"))[0]
    assert "does not name" in problems(d("plugins/shipwright-changelog/tests/golden/S15.trace.json", "brief_decision", f"{BRIEF}#FC-1"))[0]
    assert "belongs to unit A1a" in problems(ok, unit="B1")[0]
    assert "belongs to unit A1a" in problems(ok)[0]   # no unit known: a row made for one unit fits no unit-less run
    assert problems(d("other/z.txt", "brief_decision", f"{BRIEF}#FC-2")) == []   # a row for every unit still fits
    assert problems(d("other/z.txt", "brief_decision", f"{BRIEF}#FC-2"), unit="anything") == []   # unit * fits every unit
    assert "must read" in problems(d(HELPER, "brief_decision", "no-fragment"))[0]


def test_a_brief_ref_must_be_a_brief_file_and_a_fenced_row_is_an_example():
    for bad in ("docs/frozen-file-approval.md", ".shipwright/planning/campaigns/../../x.md", ".shipwright/planning/campaigns/b-FINDINGS.md",
                ".shipwright/planning/iterate/iterate-2026-07-27-x.md", ".shipwright/planning/campaigns/sub/b-BRIEF.md"):
        assert "is not a campaign brief" in problems(d(HELPER, "brief_decision", f"{bad}#FC-1"))[0], bad
    assert fa.parse_frozen_changes("~~~\n" + BRIEF_TEXT + "~~~\n") == {}
    fenced = "```\n" + BRIEF_TEXT + "```\n"
    assert fa.parse_frozen_changes(fenced) == {}
    assert set(fa.parse_frozen_changes(BRIEF_TEXT.replace("\n", "\r\n"))) == {"FC-1", "FC-2"}      # a CRLF brief reads the same
    assert problems(d(HELPER, "brief_decision", f"{BRIEF}#FC-1"), base=fenced, unit="A1a")[0].endswith("at the base commit") is True
    backticked = "| FC-3 | * | `plugins/shipwright-changelog/tests/golden/*.py` | D5 |\n"
    assert problems(d(HELPER, "brief_decision", f"{BRIEF}#FC-3"), base=backticked) == []


def test_iterate_confirmation_needs_a_signed_operator_item_and_never_in_an_unattended_unit():
    signed = [{"items": [{"kind": "change", "ac": "FR-01.09/AC01", "decided_by": "operator", "confirmed": True}], "decisions": [{"answered_via": "operator"}]}]
    inline = [{"items": signed[0]["items"], "decisions": [{"answered_via": "inline"}]}]
    selfsaid = [{"items": signed[0]["items"], "decisions": [{"answered_via": "self-reported"}]}]
    auto = [{"items": [{"kind": "change", "ac": "FR-01.09/AC01", "decided_by": "auto", "confirmed": False}]}]
    delta = d(HELPER, "iterate_confirmation", RUN)
    assert problems(delta, records=signed) == []
    assert problems(delta, records=inline) == []                                      # an attended answer in the chat
    assert "no operator-confirmed" in problems(delta, records=selfsaid)[0]            # an unsigned file answer is the run's own word
    assert "no operator-confirmed" in problems(delta, records=auto)[0]
    assert "no operator-confirmed" in problems(delta, records=[])[0]
    assert "unattended" in problems(delta, records=signed, unattended=True)[0]
    assert "names this run" in problems(d(HELPER, "iterate_confirmation", "other"), records=signed)[0]
    superseded = [signed[0], auto[0]]  # only the last freeze counts
    assert "no operator-confirmed" in problems(delta, records=superseded)[0]


def test_finding_id_is_no_authority_because_nothing_before_the_unit_resolves_it():
    assert "needs authority" in problems(d(HELPER, "finding_id", "F-01", cites=["F-01"]), unit="Wf-F-01")[0]


def test_unapproved_edits_needs_an_entry_naming_the_new_content():
    got = {TRACE: "a" * 64}
    assert fa.unapproved_edits(got, {TRACE: []})[0].startswith(TRACE)
    assert fa.unapproved_edits(got, {TRACE: [{"scenario": TRACE, "after": "b" * 64}]}) != []
    assert fa.unapproved_edits(got, {TRACE: [{"scenario": TRACE, "after": "a" * 64}]}) == []
    assert fa.unapproved_edits(got, {TRACE: [{"scenario": "other", "after": "a" * 64}]}) != []
    assert "deleted" in fa.unapproved_edits({TRACE: None}, {})[0]
    junk = fa.unapproved_edits(got, {TRACE: ["junk", None, 3, {"scenario": TRACE, "after": "a" * 64}]})   # a non-object entry is skipped, never a crash
    assert junk == []
    assert fa.unapproved_edits(got, {TRACE: ["junk"]}) != []


def test_new_deltas_compares_whole_entries_so_a_rewritten_old_entry_counts_as_new():
    old = [d(PROSE, "iterate", RUN)]
    changed = [{**old[0], "date": "2026-01-01"}]
    assert fa.new_deltas(old, old) == []
    assert fa.new_deltas(old, changed) == changed


def test_parse_frozen_changes_and_report_put_exceptions_first():
    assert fa.parse_frozen_changes(BRIEF_TEXT)["FC-2"] == {"unit": "*", "files": "other/**", "decision": "D4"}
    lines = fa.render_report([(d(PROSE, "iterate", RUN), "prose"), (d(GUARD, "chat", reason="r"), "guard")])
    assert lines[0].startswith("EXCEPTION ") and lines[1].startswith(PROSE)
