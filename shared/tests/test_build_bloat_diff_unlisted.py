"""The pull request comment names what the anti-ratchet refused."""

from __future__ import annotations

import json

import pytest
from shared.tests._anti_ratchet_repo import SCRIPT, load

RENDER = load(SCRIPT.parent / "build_bloat_diff.py")

pytestmark = pytest.mark.covers("FR-01.17/AC10")


def _comment(tmp_path, capsys, ratchet: dict) -> str:
    empty, result = tmp_path / "baseline.json", tmp_path / "ratchet.json"
    empty.write_text(json.dumps({"version": 1, "entries": []}), encoding="utf-8")
    result.write_text(json.dumps(ratchet), encoding="utf-8")
    assert RENDER.main(["--base", str(empty), "--head", str(empty), "--ratchet", str(result)]) == 0
    return capsys.readouterr().out


def test_a_newly_oversize_file_is_shown_as_blocking(tmp_path, capsys):
    body = _comment(tmp_path, capsys, {"status": "block", "ratchets": [],
                                       "unlisted": [{"path": "fresh.py", "limit": 300, "measured": 301}]})
    assert "not in the baseline (blocking)" in body
    assert "| `fresh.py` | 300 | 301 |" in body
    assert "Baseline `current`" not in body   # no empty growth table


def test_growth_and_old_debt_keep_their_own_tables(tmp_path, capsys):
    body = _comment(tmp_path, capsys, {
        "status": "block", "ratchets": [{"path": "listed.py", "baseline_current": 310, "measured": 311}],
        "new_crossings": [{"path": "debt.py", "limit": 300, "current": 320}]})
    assert "| `listed.py` | 310 | 311 |" in body
    assert "unlisted before this change (advisory" in body
    assert "not in the baseline (blocking)" not in body
