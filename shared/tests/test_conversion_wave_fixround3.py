"""Fix round 3 of the wave tools (campaign dfp-generator, G9): removal-file ownership, the findings file, the REQUIRED reader's scope, one HEAD."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

from lib import conversion_baseline as bl  # noqa: E402
from lib import conversion_closure as cc  # noqa: E402
from lib import conversion_wave as wave  # noqa: E402
from lib import conversion_wave_collect as collect  # noqa: E402
from shared.tests.test_conversion_final import CLOSED, decisions, weight_report  # noqa: E402
from shared.tests.test_conversion_wave import RESOLVED, change, ctx, refused, removal  # noqa: E402
from shared.tests.test_conversion_wave_cli import commit, git, make_repo, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC94", "FR-01.11/AC95", "FR-01.11/AC96")

T0 = ".shipwright/planning/campaigns/dfp-acme-t0"
C = ctx(t0_rel=T0, findings_rel="docs/FINDINGS.md")


# --- the allowlist under T0's folder -------------------------------------------------------------------------------------------------------

def test_a_removing_unit_writes_its_own_file_and_must_write_it():
    chg = removal("Ww-W-01", "W-01")
    refused({**chg, "touched": []}, C, "writes its row to")
    ok = wave.check({**chg, "touched": [f"{T0}/removed/W-01.json", f"{T0}/probe_records.json"]}, C)
    assert ok["ok"], ok


def test_a_unit_that_removes_nothing_may_not_write_a_removal_file():
    row = f"{T0}/removed/W-07.json"
    refused(change("Ww-W-07", touched=[row]), C, "only a unit that removes a gate")   # answered keep + write the promise
    refused(change("Wf-F-01", touched=[f"{T0}/removed/F-01.json"]), C, "only a unit that removes a gate")


def test_a_conditional_removal_that_falls_back_to_later_writes_no_row():
    res = {**RESOLVED, "weight": {**RESOLVED["weight"], "W-03": {"entry": "e-fix", "do": "remove_if_tp_test"}}}   # no named test: falls back
    out = wave.check({**removal("Ww-W-03", "W-03"), "touched": [f"{T0}/removed/W-03.json"]}, ctx(resolved=res, t0_rel=T0))
    assert out["fallback_later"] is True and any("only a unit that removes a gate" in r for r in out["refusals"])


@pytest.mark.parametrize("other", ["notes.txt", "removed/W-02.json", "removed/sub/x.json", "savings.json", "removed.json"])
def test_any_other_file_under_the_t0_folder_is_refused(other):
    refused(change("Ww-W-07", touched=[f"{T0}/{other}"]), C, "under T0's folder a wave unit writes only")


# --- the findings file ---------------------------------------------------------------------------------------------------------------------

def test_a_wave_unit_may_change_only_its_own_disposition_line():
    own = ["-Disposition: F-01: later", "+Disposition: F-01: unit Wf-F-01"]
    assert wave.check(change("Wf-F-01", findings_lines=own), C)["ok"]
    for line in ("-| F-02 | Two |", "+| F-09 | Nine |", "-Disposition: F-02: later", "+Disposition: F-02: unit Wf-F-01", "+Disposition: F-011: x"):
        refused(change("Wf-F-01", findings_lines=[*own, line]), C, "only the disposition line of its own id")


def test_the_collector_reads_the_findings_file_diff_between_the_branch_point_and_head(tmp_path):
    findings = tmp_path / "docs" / "FINDINGS.md"
    findings.parent.mkdir()
    findings.write_text(CLOSED, encoding="utf-8")
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, "base")
    assert collect._findings_lines(tmp_path, base, base, "docs/FINDINGS.md") == []
    findings.write_text(CLOSED.replace("| F-02 | Two |\n", "").replace("Disposition: F-01: unit Wf-F-01", "Disposition: F-01: later"), encoding="utf-8")
    head = commit(tmp_path)
    got = collect._findings_lines(tmp_path, base, head, "docs/FINDINGS.md")
    assert "-| F-02 | Two |" in got and "+Disposition: F-01: later" in got and not any(x.startswith(("---", "+++", "@@")) for x in got)
    assert collect._findings_lines(tmp_path, base, head, None) == []


def test_a_finding_that_gate_one_listed_and_the_file_no_longer_holds_keeps_the_closure_open():
    listed = decisions()
    listed["findings"] = {"F-01": "take along", "F-02": "later", "F-05": "later"}
    out = cc.closure(CLOSED, listed, weight_report())
    assert out["ok"] is False and "F-05 was listed at gate 1 but is no longer in the findings file" in out["findings_problems"]
    listed["findings"].pop("F-05")
    assert cc.closure(CLOSED, listed, weight_report())["ok"] is True


# --- the REQUIRED reader: every module-time form ---------------------------------------------------------------------------------------------

FORMS = [
    "with open('x') as REQUIRED[0]:\n    pass\n",
    "a, REQUIRED[0] = 1, 2\n",
    "for REQUIRED[0] in [1]:\n    pass\n",
    "x = [1 for REQUIRED[0] in [1]]\n",
    "def f(x=(REQUIRED := ('b.py',))):\n    pass\n",
    "def f(*, x=(REQUIRED := 1)):\n    pass\n",
    "def f(x: (REQUIRED := 1)):\n    pass\n",
    "def f() -> (REQUIRED := 1):\n    pass\n",
    "@(REQUIRED := print)\ndef f():\n    pass\n",
    "class K((REQUIRED := object)):\n    pass\n",
    "class K(metaclass=(REQUIRED := type)):\n    pass\n",
    "class K:\n    REQUIRED[0] = 1\n",
    "f = lambda x=(REQUIRED := 1): x\n",
    "match 1:\n    case REQUIRED:\n        pass\n",
    "match [1]:\n    case [*REQUIRED]:\n        pass\n",
    "match {}:\n    case {**REQUIRED}:\n        pass\n",
    "match 1:\n    case int() as REQUIRED:\n        pass\n",
    "import os as REQUIRED\n",
    "try:\n    pass\nexcept Exception as REQUIRED:\n    pass\n",
]


@pytest.mark.parametrize("form", FORMS)
def test_every_module_time_form_that_rebinds_or_edits_required_is_refused(form):
    with pytest.raises(ValueError, match="exactly once"):
        bl.required_paths('REQUIRED = ("a.py",)\n' + form)


def test_names_inside_function_bodies_and_class_attributes_stay_allowed():
    source = 'REQUIRED = ("a.py",)\ndef f(x=1):\n    REQUIRED = 2\n    with open("x") as REQUIRED:\n        pass\nclass K:\n    REQUIRED = 3\ng = lambda REQUIRED: REQUIRED\n'
    assert bl.required_paths(source) == {"a.py"}


# --- HEAD is resolved once ---------------------------------------------------------------------------------------------------------------

def test_check_resolves_head_once_and_uses_it_for_the_guard_the_view_and_the_collector(tmp_path, monkeypatch):
    import conversion_wave as cli
    repo = make_repo(tmp_path)
    git(repo, "init", "-q")
    base = commit(repo, "base")
    calls = []
    real = cli.conversion_wave_collect.head_commit

    def counting(root):
        calls.append(root)
        return real(root)
    monkeypatch.setattr(cli.conversion_wave_collect, "head_commit", counting)
    rc, out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", base)
    assert rc == 0 and len(calls) == 1, (err, calls)   # nothing changed: no item needed, the point is the single HEAD lookup
    assert '"head"' in out
