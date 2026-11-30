"""A4 (config path-field integrity) after the root-files move (campaign R1d-2, BRIEF 4.7.5).

A4 finds a config in ``.shipwright/config/`` as well as at the root. Unverifiable is a FAIL, never the
silent skip it used to be: a config that exists but cannot be read, and a config the project's own
``audit_config.json`` declares that is missing in both places. Under the built-in defaults an absent
config stays a skip: a project may simply not have one.
"""

from __future__ import annotations

import json
import sys

import pytest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit import audit_detector, group_a  # noqa: E402

_CFG = {"a4_path_fields": ["plan_config.spec_file"]}


def _a4(root: Path, cfg=None):
    return next(f for f in group_a.run(root, cfg or _CFG, None) if f.check_id == "A4")


@pytest.mark.covers("FR-01.10")
def test_a4_reads_a_moved_config_and_fails_on_an_unreadable_one(tmp_path):
    assert _a4(tmp_path).status == "skip"                          # absent, built-in defaults
    moved = tmp_path / ".shipwright" / "config" / "shipwright_plan_config.json"
    moved.parent.mkdir(parents=True)
    moved.write_text(json.dumps({"spec_file": "spec.md"}), encoding="utf-8")
    assert _a4(tmp_path).status == "fail"                          # read in the new place: spec.md missing
    (tmp_path / "spec.md").write_text("x", encoding="utf-8")
    assert _a4(tmp_path).status == "pass"
    moved.write_text("{not json", encoding="utf-8")
    finding = _a4(tmp_path)
    assert finding.status == "fail" and "unverifiable: config unreadable" in finding.detail
    moved.write_text('{"spec_file": ' + "9" * 5000 + "}", encoding="utf-8")   # int-limit ValueError
    assert _a4(tmp_path).status == "fail"


@pytest.mark.covers("FR-01.10")
def test_an_unreadable_root_config_fails_too(tmp_path):
    (tmp_path / "shipwright_plan_config.json").write_bytes(b"\xff\xfe not utf-8")
    finding = _a4(tmp_path)
    assert finding.status == "fail" and "plan_config (unverifiable" in finding.detail


@pytest.mark.covers("FR-01.10")
def test_a_declared_config_missing_in_both_places_fails(tmp_path):
    (tmp_path / "audit_config.json").write_text(json.dumps(_CFG), encoding="utf-8")
    cfg = audit_detector.load_audit_config(tmp_path)
    assert cfg["a4_declared"] is True
    finding = _a4(tmp_path, cfg)
    assert finding.status == "fail" and "declared config missing in both places" in finding.detail
    assert audit_detector.load_audit_config(tmp_path / "nowhere").get("a4_declared") is None   # defaults


@pytest.mark.covers("FR-01.10")
def test_a_config_saved_with_a_byte_order_mark_is_read(tmp_path):
    (tmp_path / "spec.md").write_text("x", encoding="utf-8")
    (tmp_path / "shipwright_plan_config.json").write_text('{"spec_file": "spec.md"}', encoding="utf-8-sig")
    assert _a4(tmp_path).status == "pass"
