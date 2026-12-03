"""Fix round 2 of the wave tools (campaign dfp-generator, G9): released units, one removal file per unit, scope of the REQUIRED reader, fail-closed inputs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_wave as cli  # noqa: E402
import conversion_wave_inputs as inputs  # noqa: E402
from lib import conversion_baseline as bl  # noqa: E402
from lib import conversion_final as cf  # noqa: E402
from lib import conversion_stops as stops  # noqa: E402
from lib import conversion_wave as wave  # noqa: E402
from lib import conversion_wave_collect as collect  # noqa: E402
from shared.tests.test_conversion_wave import change, ctx, refused, removal  # noqa: E402
from shared.tests.test_conversion_wave_fixround import render  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC94", "FR-01.11/AC95", "FR-01.11/AC96")

T0 = ".shipwright/planning/campaigns/dfp-acme-t0"
ROW = {"row": "W-01", "name": "idle check", "kind": "verifier", "lines": 4, "runtime_seconds": None, "runtime_source": None, "gates": 1}


# --- released units are derived from the loop, no stamp needed ----------------------------------------------------------------------------------

def test_a_unit_that_failed_after_a_retry_and_everything_behind_it_is_released_without_any_stamp():
    units = [{"id": "Tz", "status": "merged"}, {"id": "T2", "status": "failed", "attempt": 1, "failure_reason": "red twice", "depends_on": ["Tz"]},
             {"id": "T3", "status": "pending", "depends_on": ["T2"]}, {"id": "T4", "status": "pending", "depends_on": ["T3"]}, {"id": "T5", "status": "pending", "depends_on": ["Tz"]}]
    assert cf.released_ids(units) == {"T2", "T3", "T4"}
    doc, problems = render(units)
    assert problems == ["unit T5 is pending, not merged"] and "## Units that were released" in doc
    assert "move of block 3" in doc   # a dependent that never ran is listed with the released unit


def test_a_first_failure_and_an_unstamped_hold_still_block_the_report():
    units = [{"id": "Tz", "status": "merged"}, {"id": "T2", "status": "failed", "attempt": 0}, {"id": "T3", "status": "held"}]
    assert cf.released_ids(units) == set()
    assert render(units)[1] == ["unit T2 is failed, not merged", "unit T3 is held, not merged"]
    stamped = [{"id": "Tz", "status": "merged"}, {"id": "T3", "status": "held", "decided_by": "rule"}]
    assert render(stamped)[1] == []   # the stamp stays an accepted source


def test_a_merged_dependent_is_never_called_released():
    units = [{"id": "T2", "status": "failed", "attempt": 2}, {"id": "T3", "status": "merged", "depends_on": ["T2"]}]
    assert cf.released_ids(units) == {"T2"}


# --- one removal file per unit -------------------------------------------------------------------------------------------------------------

def test_removal_rows_are_collected_from_one_file_per_unit(tmp_path):
    (tmp_path / "removed").mkdir()
    (tmp_path / "savings.json").write_text(json.dumps({"version": 1, "tz": {}, "after_wave": {}}), encoding="utf-8")
    (tmp_path / "removed" / "W-01.json").write_text(json.dumps(ROW), encoding="utf-8")
    got = inputs.savings(tmp_path)
    assert got["removed"] == [ROW] and inputs.savings(tmp_path / "nowhere") is None
    (tmp_path / "removed" / "W-02.json").write_text(json.dumps(ROW), encoding="utf-8")   # the file's name and its row disagree
    with pytest.raises(inputs.Unusable, match="whose `row` is the file's name"):
        inputs.savings(tmp_path)
    (tmp_path / "removed" / "W-02.json").unlink()
    (tmp_path / "savings.json").write_text(json.dumps({"version": 1, "tz": {}, "after_wave": {}, "removed": [ROW]}), encoding="utf-8")
    with pytest.raises(inputs.Unusable, match="one file per wave unit"):
        inputs.savings(tmp_path)


def test_a_wave_unit_may_write_only_its_own_removal_file():
    c = ctx(t0_rel=T0)
    assert wave.check({**removal("Ww-W-01", "W-01"), "touched": [f"{T0}/removed/W-01.json"]}, c)["ok"]
    for other in (f"{T0}/savings.json", f"{T0}/removed/W-02.json"):
        refused(change("Ww-W-01", touched=[other]), c, "under T0's folder")


def test_the_orphan_list_reads_a_missing_file_as_open_and_any_other_shape_as_unusable(tmp_path):
    assert inputs.orphans(tmp_path) is None
    (tmp_path / "orphans.json").write_text(json.dumps({"orphans": ["a::b"]}), encoding="utf-8")
    assert inputs.orphans(tmp_path) == ["a::b"]
    (tmp_path / "orphans.json").write_text(json.dumps({"orphans": [1]}), encoding="utf-8")
    with pytest.raises(inputs.Unusable, match="orphans.json must be"):
        inputs.orphans(tmp_path)


# --- aliases reach entries that T0's file does not carry them for ----------------------------------------------------------------------------

def test_a_required_check_given_as_the_reported_name_matches_a_weight_entry_without_aliases():
    weight = json.dumps({"entries": [{"id": "ci_job:ci.yml:acme-tests", "kind": "ci_job", "name": "acme-tests", "source": ".github/workflows/ci.yml", "anchors": []}]})
    base = [{"id": "ci_job:ci.yml:acme-tests", "aliases": ["Acme tests"]}]
    entry = inputs.entries_with_aliases(weight, base)["ci_job:ci.yml:acme-tests"]
    assert entry["aliases"] == ["Acme tests"]
    hit = bl.baseline_hits(entry, {"required_checks": {"Acme tests"}})
    assert hit == ["required_check:acme-tests"]


# --- fail-closed reading ---------------------------------------------------------------------------------------------------------------------

def test_a_changed_python_file_that_cannot_be_read_is_an_error_not_zero_lines(tmp_path):
    with pytest.raises(RuntimeError, match="cannot read"):
        collect._line_count(tmp_path, "0" * 40, "gone.py")


def test_a_timeout_or_other_subprocess_error_exits_two(monkeypatch, capsys):
    import subprocess

    def boom(_args):
        raise subprocess.TimeoutExpired("git", 60)
    monkeypatch.setattr(cli, "cmd_closure", boom)
    rc = cli.main(["closure", "--definition", "d.json"])
    assert rc == 2 and "TimeoutExpired" in capsys.readouterr().err


@pytest.mark.parametrize("value", [{}, 0, "", None])
def test_a_present_key_that_is_not_a_list_is_refused_even_when_it_looks_empty(value):
    with pytest.raises(ValueError, match="units"):
        stops.evaluate({"units": value}, partial=True)
    with pytest.raises(ValueError, match="moves"):
        wave.check(change(moves=value), ctx())


# --- the REQUIRED reader looks at module scope -----------------------------------------------------------------------------------------------

def test_a_local_name_or_parameter_called_required_is_not_a_binding_of_the_module_constant():
    source = 'REQUIRED = ("a.py",)\n\ndef f(REQUIRED):\n    REQUIRED = 1\n    return REQUIRED\n\nclass K:\n    REQUIRED = 2\n'
    assert bl.required_paths(source) == {"a.py"}


@pytest.mark.parametrize("tail", ["REQUIRED[0] = 'b.py'\n", "REQUIRED.x = 1\n", "del REQUIRED[0]\n", "def g():\n    global REQUIRED\n"])
def test_an_edit_of_the_constant_or_a_global_declaration_is_refused(tail):
    with pytest.raises(ValueError, match="exactly once"):
        bl.required_paths('REQUIRED = ["a.py"]\n' + tail)


def test_a_note_on_a_bloat_entry_may_change_other_fields_may_not():
    entry = {"path": "big.py", "limit": 300, "current": 340, "state": "grandfathered", "note": "old"}
    ok = wave.check(change("Ww-W-01", bloat={"before": [entry], "after": [{**entry, "note": "split soon"}]}), ctx())
    assert not any("changed" in r for r in ok["refusals"])
    refused(change("Ww-W-01", bloat={"before": [entry], "after": [{**entry, "state": "exception"}]}), ctx(), "state changed")
