"""R1e-2 (BRIEF 12.c, 12.e): the compliance audit and the RTM gate meet two copies of a moving file.

A4 FAILS (unverifiable is never a skip, 4.7.5) and the audit goes on; the RTM gate falls back to the default
threshold and says why in its warnings instead of raising into the commit hook.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))
sys.path.append(str(Path(__file__).resolve().parents[3] / "shared" / "testkit"))
import layout_states as ls  # noqa: E402

from scripts.audit import audit_detector, group_a  # noqa: E402
sys.path.insert(0, str(PLUGIN_ROOT / "scripts" / "lib"))  # rtm_gate_support loads its sibling modules by name
import rtm_gate_support  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def test_two_copies_of_the_audit_config_fail_a4_and_the_audit_goes_on(tmp_path):
    ls.two_copies(tmp_path, "audit_config")
    cfg = audit_detector.load_audit_config(tmp_path)
    assert "both_copies" in cfg["layout_error"]
    a4 = next(f for f in group_a.run(tmp_path, cfg, None) if f.check_id == "A4")
    assert a4.status == "fail" and "both_copies" in a4.detail


def test_two_copies_of_a_declared_config_fail_a4_by_name(tmp_path):
    ls.two_copies(tmp_path, "build_config")
    status, detail, _ = group_a._check_a4_config_paths(tmp_path, ["build_config.plan_file"], declared=True)
    assert status == "fail" and "build_config" in detail and "both_copies" in detail
    assert "delete" in detail and "commit" in detail  # the resolver's repair instructions, not a code alone


def test_the_rtm_gate_uses_the_default_threshold_and_says_why(tmp_path):
    ls.two_copies(tmp_path, "compliance_config")
    threshold, warnings, baseline = rtm_gate_support.read_threshold(str(tmp_path))
    assert threshold == rtm_gate_support.DEFAULT_THRESHOLD and baseline is None
    assert any("both_copies" in w for w in warnings)


def test_a_partial_audit_run_refuses_while_the_audit_config_is_in_two_places(tmp_path):
    ls.two_copies(tmp_path, "audit_config")
    report = audit_detector.run_all(tmp_path, only=["B"], run_gate=False)
    assert report.import_gate_error and "both_copies" in report.import_gate_error and not report.groups_run


def test_a_mixed_selection_with_a_reports_the_fault_through_a4(tmp_path):
    ls.two_copies(tmp_path, "audit_config")
    from scripts.audit._registry import register_all  # noqa: PLC0415
    register_all()
    report = audit_detector.run_all(tmp_path, only=["A", "B"], run_gate=False)
    assert any(f.status == "fail" and "both_copies" in (f.detail or "") for f in report.findings if f.check_id == "A4")
    assert "A" in report.groups_run and "B" in report.groups_run
