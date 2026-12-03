"""Fix round 4 of the wave tools (campaign dfp-generator, G9): a conditional row that falls back writes no row, probe records are the unit's own, the findings diff fails closed."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_wave as wave  # noqa: E402
from lib import conversion_wave_collect as collect  # noqa: E402
from shared.tests.test_conversion_wave import RESOLVED, TEST_ID, change, ctx, refused, removal  # noqa: E402
from shared.tests.test_conversion_wave_cli import commit, git  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC94", "FR-01.11/AC95", "FR-01.11/AC96")

T0 = ".shipwright/planning/campaigns/dfp-acme-t0"
ROW = f"{T0}/removed/W-03.json"
C = ctx(t0_rel=T0)


def conditional(**kw):
    res = {**RESOLVED, "weight": {**RESOLVED["weight"], "W-03": {"entry": "e-guard", "do": "remove_if_tp_test", **kw}}}
    return ctx(resolved=res, t0_rel=T0)


def test_a_conditional_row_that_deletes_nothing_falls_back_to_later_and_exits_clean():
    out = wave.check(change("Ww-W-03", touched=[]), conditional())
    assert out["ok"] is True and out["fallback_later"] is True, out   # the runner records the row later


def test_the_same_unit_writing_a_row_file_without_a_removal_is_refused():
    refused(change("Ww-W-03", touched=[ROW]), conditional(), "only a unit that removes a gate")


def test_a_conditional_row_that_removes_must_write_its_row_and_may_then():
    chg = removal("Ww-W-03", "W-03", promise_test=TEST_ID)
    assert not wave.check({**chg, "touched": []}, conditional(tp_test=TEST_ID))["ok"]
    out = wave.check({**chg, "touched": [ROW]}, conditional(tp_test=TEST_ID))
    assert out["ok"], out


def test_a_unit_answered_remove_that_removes_nothing_is_refused():
    refused(change("Ww-W-01", touched=[]), C, "answered remove but nothing was removed")


# --- probe records belong to the unit's own row ----------------------------------------------------------------------------------------------

def record(row):
    return {"test_id": TEST_ID, "row": row, "broken_condition": "x", "red_run_id": "r"}


def probe_check(unit, base, head, row):
    chg = {**removal(unit, row, promise_test=TEST_ID), "touched": [ROW if row == "W-03" else f"{T0}/removed/{row}.json"]}
    c = ctx(t0_rel=T0, probes={"version": 1, "records": head}, probes_base={"version": 1, "records": base})
    return wave.check(chg, c)["refusals"]


def test_a_removing_unit_may_add_its_own_record_but_not_change_another_rows():
    mine, theirs = record("W-01"), record("W-02")
    assert not any("probe_records.json: a wave unit may" in r for r in probe_check("Ww-W-01", [theirs], [theirs, mine], "W-01"))
    assert any("a wave unit may add or change only records of its own row" in r for r in probe_check("Ww-W-01", [theirs], [theirs, mine, record("W-09")], "W-01"))
    assert any("only records of its own row" in r for r in probe_check("Ww-W-01", [theirs], [], "W-01"))   # another row's record dropped
    assert any("only records of its own row" in r for r in probe_check("Ww-W-01", [theirs], [{**theirs, "red_run_id": "forged"}], "W-01"))


def test_a_unit_that_removes_nothing_may_not_touch_the_probe_records():
    found = wave.check(change("Ww-W-07"), ctx(t0_rel=T0, probes={"version": 1, "records": [record("W-07")]}, probes_base={"version": 1, "records": []}))["refusals"]
    assert any("only a removing unit may touch the file" in r for r in found)
    same = ctx(t0_rel=T0, probes={"version": 1, "records": [record("W-02")]}, probes_base={"version": 1, "records": [record("W-02")]})
    assert wave.check(change("Ww-W-07"), same)["ok"]   # byte-equal records: nothing touched


# --- the findings diff fails closed ----------------------------------------------------------------------------------------------------------

def test_a_findings_file_that_cannot_be_read_at_head_is_an_error_and_lines_are_compared_by_content(tmp_path):
    (tmp_path / "f.md").write_text("one\n-- dashes\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, "base")
    with pytest.raises(RuntimeError, match="cannot read the findings file"):
        collect._findings_lines(tmp_path, base, base, "missing.md")
    (tmp_path / "f.md").write_text("one\n++plus\n", encoding="utf-8")
    head = commit(tmp_path)
    assert collect._findings_lines(tmp_path, base, head, "f.md") == ["--- dashes", "+++plus"]   # content lines that look like diff headers are kept
