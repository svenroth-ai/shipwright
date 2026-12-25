"""A confirmed size keeps the risk floors; a failed clean-up is reported and recoverable (#1345)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_operator_unit_commands as base  # noqa: E402


@pytest.mark.covers("FR-01.29/AC146")
def test_a_real_risk_in_the_spec_still_raises_a_confirmed_unit(tmp_path):
    spec = tmp_path / "unit.md"
    spec.write_text("# U\n\nComplexity confirmed: trivial - checked by me, one line\n\n## Goal\n\n"
                    "Change the auth session check.\n", encoding="utf-8")
    result = base._classify(tmp_path, spec)
    assert result["risk_flags"] and result["estimate"] != "trivial"


@pytest.mark.covers("FR-01.29/AC147")
def test_a_failed_blocker_clear_exits_nonzero_and_a_rerun_recovers(tmp_path, monkeypatch):
    work, merged = base._campaign(tmp_path, None)
    monkeypatch.setattr(base.mark_tool, "pull_request", lambda _cwd, _n: {
        "state": "MERGED", "mergeCommit": {"oid": merged}, "headRefName": "iterate/u1", "title": "unit"})
    base._person(monkeypatch, "U1#7")

    def broken(_root, _run_id):
        raise OSError("disk full")

    monkeypatch.setattr(base.mark_tool, "clear_hard_blocker", broken)
    assert base._mark(work) == 1
    assert base._row(work)["status"] == "merged"

    monkeypatch.setattr(base.mark_tool, "clear_hard_blocker", lambda _root, _run_id: True)
    assert base._mark(work) == 0


@pytest.mark.covers("FR-01.29/AC146")
@pytest.mark.parametrize("status", ["merged", "running"])
def test_a_unit_that_moved_while_the_person_typed_is_not_requeued(tmp_path, monkeypatch, status):
    spec = tmp_path / "unit.md"
    spec.write_text(base.SPEC, encoding="utf-8")
    state = tmp_path / "campaign-demo" / ".shipwright" / "loop_state.json"
    state.parent.mkdir(parents=True)
    body = {"loop_id": "l", "kind": "sub_iterate", "units": [{"id": "U1", "status": "failed"}]}
    state.write_text(json.dumps(body), encoding="utf-8")
    base._person(monkeypatch, "small")

    def moved(_prompt=""):
        body["units"][0]["status"] = status
        state.write_text(json.dumps(body), encoding="utf-8")
        return "small"

    monkeypatch.setattr("builtins.input", moved)
    assert base._confirm(tmp_path, spec, "small", base.REASON) == 1
    assert json.loads(state.read_text(encoding="utf-8"))["units"][0]["status"] == status
    assert spec.read_text(encoding="utf-8") == base.SPEC
