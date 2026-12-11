"""A fix-wave unit whose diff touches nothing an ac-at-start item could authorize needs no item (dfp-grade Wf-F-09: the promise tests already existed)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

from lib import conversion_wave as wave  # noqa: E402
from lib import conversion_wave_collect as collect  # noqa: E402
from shared.tests.test_conversion_wave import change, ctx, refused  # noqa: E402
from shared.tests.test_conversion_wave_cli import commit, git, make_repo, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC145")

NO_ITEM = "no ac-at-start"
FINDINGS = ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"


def test_a_finding_fix_that_changes_nothing_a_lock_or_item_covers_passes_without_an_item():
    out = wave.check(change("Wf-F-01", ac_items=[]), ctx())
    assert out["ok"] is True and out["refusals"] == [] and out["fallback_later"] is False, out


@pytest.mark.parametrize("unit", ["Ww-W-01", "Ww-W-07"])
def test_an_empty_gate_unit_is_still_refused_without_an_item(unit):   # an empty keep+promise unit wrote no promise; an empty removal unit removed nothing
    out = wave.check(change(unit, ac_items=[]), ctx())
    assert any(NO_ITEM in r for r in out["refusals"]), out


def test_a_finding_fix_that_refreshes_the_promise_export_needs_the_item():   # a changed criterion shows up only as a refreshed export, never as a lock move
    export = ".shipwright/planning/campaigns/dfp-acme-t0/export/acme.json"
    refused(change(ac_items=[], touched=[export]), ctx(fresh_export=export), NO_ITEM)
    assert wave.check(change(ac_items=[{"kind": "change", "ac": "FR-09.01/AC01"}], touched=[export]), ctx(fresh_export=export))["ok"] is True


def test_a_finding_fix_that_touches_a_file_of_the_golden_folder_needs_the_item():   # the promise list or a promise test edited in place moves no lock entry
    golden = "plugins/acme/tests/golden"
    for path in (f"{golden}/promise_list.json", f"{golden}/test_promise_a.py"):
        refused(change(ac_items=[], touched=[path]), ctx(golden_dir=golden), NO_ITEM)
    assert wave.check(change(ac_items=[], touched=["plugins/acme/tests/golden_other/x.py", FINDINGS]), ctx(golden_dir=golden))["ok"] is True

def test_a_unit_that_only_writes_its_disposition_line_passes_without_an_item():
    out = wave.check(change(ac_items=[], touched=[FINDINGS], findings_lines=["-Disposition: F-01: open", "+Disposition: F-01: unit Wf-F-01"]), ctx())
    assert out["ok"] is True, out


@pytest.mark.parametrize("extra", [{"moves": [{"scenario": "p::t", "field": None}]}, {"moves": [{"scenario": "REQUIRED:x.py", "field": None}]},
                                   {"deltas": [{"scenario": "s", "field": "f", "cites": ["F-01"]}]}, {"removals": [{"row": None, "files": ["a.py"]}]},
                                   {"gone": ["e-ci"]}, {"deltas_dropped": [{"scenario": "s", "field": "f"}]}, {"required_dropped": ["a.py"]},
                                   {"required_touched": ["shared/testkit/promise_hash.py"]}])   # a harness file edited in place, in a plugin with no freeze lock yet
def test_a_unit_that_touches_something_an_item_authorizes_is_still_refused_without_one(extra):
    out = wave.check(change(ac_items=[], **extra), ctx())
    assert any(NO_ITEM in r for r in out["refusals"]), out


def test_an_item_of_another_kind_does_not_count_for_a_unit_that_changes_a_lock_entry():
    out = wave.check(change(ac_items=[{"kind": "unchanged", "ac": "x"}], moves=[{"scenario": "p::t", "field": None}]), ctx())
    assert any(NO_ITEM in r for r in out["refusals"]), out


def test_a_unit_that_changes_another_line_of_the_findings_file_is_refused_for_that_line_not_for_the_item():
    out = wave.check(change(ac_items=[], findings_lines=["-| F-01 | One |", "+| F-01 | Uno |"]), ctx(findings_rel="f.md"))
    assert not any(NO_ITEM in r for r in out["refusals"]) and any("only the disposition line" in r for r in out["refusals"]), out


def test_the_command_passes_a_unit_whose_commit_only_closes_its_disposition_line(tmp_path):
    repo = make_repo(tmp_path)
    git(repo, "init", "-q")
    findings = repo / FINDINGS
    findings.write_text(findings.read_text(encoding="utf-8").replace("Disposition: F-01: unit Wf-F-01", "Disposition: F-01: open"), encoding="utf-8")
    commit(repo, "base")
    base = collect.head_commit(repo)
    findings.write_text(findings.read_text(encoding="utf-8").replace("Disposition: F-01: open", "Disposition: F-01: unit Wf-F-01"), encoding="utf-8")
    commit(repo, "closes the disposition only")
    rc, out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", base)
    verdict = json.loads(out)
    assert rc == 0 and verdict["refusals"] == [], (err, verdict)


def test_the_collector_reports_a_required_harness_file_edited_in_place_in_a_plugin_without_a_freeze_lock(tmp_path):
    g = "plugins/acme/tests/golden"
    (tmp_path / g).mkdir(parents=True)
    (tmp_path / g / "test_trace_freeze.py").write_text('REQUIRED = ("h.py",)\n', encoding="utf-8")   # no golden.lock.json yet
    (tmp_path / "h.py").write_text("x\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, "base")
    (tmp_path / "h.py").write_text("y\n", encoding="utf-8")
    got = collect.collect(tmp_path, base, commit(tmp_path), "Wf-F-01", g)
    assert got["moves"] == [] and got["required_touched"] == ["h.py"]
    assert wave.check(change(ac_items=[], **{k: got[k] for k in ("required_touched",)}), ctx())["ok"] is False