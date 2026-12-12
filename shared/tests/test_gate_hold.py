"""The gate hold (campaign dfp-generator, G6): the flag, ``next-batch`` exit 7, and the places that name it."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from lib import gate_hold
from lib.loop_claim import cmd_next_batch

REPO = Path(__file__).resolve().parents[2]
REFS = REPO / "plugins" / "shipwright-iterate" / "skills" / "iterate" / "references"
UNIT = {"attempt": 0, "depends_on": []}


def _state(tmp_path: Path, statuses=("merged",), **extra) -> Path:
    path = tmp_path / ".shipwright" / "loop_state.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {"loop_id": "l", "kind": "sub_iterate", "branch_strategy": "independent",
             "units": [{"id": f"U{i}", "status": s, **UNIT} for i, s in enumerate(statuses)]}
    state.update(extra)
    path.write_text(json.dumps(state), encoding="utf-8")
    return path


def _next(path: Path) -> int:
    return cmd_next_batch(argparse.Namespace(state=str(path), max_parallel=2, campaign_worktree=None))


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.covers("FR-01.27/AC82")
def test_set_is_idempotent_and_keeps_the_original_age(tmp_path):
    path = _state(tmp_path)
    first = gate_hold.set_hold(path, campaign="dfp-x")
    assert first["campaign"] == "dfp-x" and first["gate"] == "gate-1" and _read(path)["gate_hold"] == first
    assert gate_hold.set_hold(path, campaign="dfp-x") == first   # a repeated init does not reset the clock


@pytest.mark.covers("FR-01.27/AC82")
def test_set_refuses_a_finalized_loop_and_a_section_loop(tmp_path):
    with pytest.raises(ValueError, match="finalized"):
        gate_hold.set_hold(_state(tmp_path, finalized=True), campaign="c")
    with pytest.raises(ValueError, match="sub_iterate"):
        gate_hold.set_hold(_state(tmp_path, kind="section"), campaign="c")


@pytest.mark.covers("FR-01.27/AC82")
def test_next_batch_answers_exit_7_with_the_age_instead_of_done(tmp_path, capsys):
    path = _state(tmp_path)
    assert _next(path) == 2 and json.loads(capsys.readouterr().out)["done"] is True   # no hold: the ordinary all-done answer
    gate_hold.set_hold(path, campaign="dfp-x")
    assert _next(path) == gate_hold.GATE_HOLD_EXIT == 7
    out = json.loads(capsys.readouterr().out)
    assert out["gate_hold"] is True and out["done"] is False and out["claimed"] == [] and out["stale"] is False
    assert out["campaign"] == "dfp-x" and out["age"] and "Stop" in out["reason"]
    assert "finalized" not in _read(path)   # nothing drained or finalized


@pytest.mark.covers("FR-01.27/AC82")
def test_a_hold_with_an_unmerged_unit_is_the_ordinary_terminal_case(tmp_path, capsys):
    for statuses in (("merged", "failed"), ("held",)):
        path = _state(tmp_path, statuses=statuses)
        gate_hold.set_hold(path, campaign="c")
        assert _next(path) == 2   # no gate follows a failed or held unit
        capsys.readouterr()


@pytest.mark.covers("FR-01.27/AC82")
def test_a_t0_held_only_for_an_unconfirmed_merge_still_holds_the_gate(tmp_path, capsys):
    path = _state(tmp_path)
    state = _read(path)
    state["units"][0].update(status="held", reason_code="merge_confirmation_timeout")
    path.write_text(json.dumps(state), encoding="utf-8")
    gate_hold.set_hold(path, campaign="c")
    assert _next(path) == 7
    state["units"][0]["reason_code"] = "ac_question_requires_operator"
    path.write_text(json.dumps(state), encoding="utf-8")
    capsys.readouterr()
    assert _next(path) == 2   # a real hold is still the ordinary terminal case


@pytest.mark.covers("FR-01.27/AC82")
def test_a_pending_unit_is_still_claimed_under_a_hold(tmp_path, capsys):
    path = _state(tmp_path, statuses=("merged", "pending"))
    gate_hold.set_hold(path, campaign="c")
    assert _next(path) == 0 and json.loads(capsys.readouterr().out)["claimed"][0]["id"] == "U1"


@pytest.mark.covers("FR-01.27/AC82")
def test_an_old_hold_is_reported_stale_and_never_released(tmp_path, capsys):
    path = _state(tmp_path)
    state = _read(path)
    state["gate_hold"] = {"gate": "gate-1", "campaign": "c", "set_at": (datetime.now(timezone.utc) - timedelta(days=3, hours=2)).isoformat()}
    path.write_text(json.dumps(state), encoding="utf-8")
    assert _next(path) == 7
    out = json.loads(capsys.readouterr().out)
    assert out["stale"] is True and out["age"].startswith("3d 2h")
    assert _next(path) == 7 and "gate_hold" in _read(path)   # asking again changes nothing


@pytest.mark.covers("FR-01.27/AC82")
def test_clear_needs_a_reason_and_restores_the_all_done_answer(tmp_path, capsys):
    path = _state(tmp_path)
    gate_hold.set_hold(path, campaign="c")
    with pytest.raises(ValueError, match="reason"):
        gate_hold.clear_hold(path, reason="  ")
    cleared = gate_hold.clear_hold(path, reason="gate 1 answered")
    assert cleared["cleared_because"] == "gate 1 answered" and "gate_hold" not in _read(path)
    assert _read(path)["gate_hold_history"] == [cleared] and cleared["cleared_at"]   # the audit trail
    assert _next(path) == 2
    with pytest.raises(ValueError, match="no gate hold"):
        gate_hold.clear_hold(path, reason="again")


@pytest.mark.covers("FR-01.27/AC82")
def test_the_flag_survives_a_new_process_and_a_repeated_loop_init(tmp_path):
    path = _state(tmp_path, statuses=("pending",))
    gate_hold.set_hold(path, campaign="c")
    before = _read(path)["gate_hold"]
    units = tmp_path / "status.json"
    units.write_text(json.dumps({"sub_iterates": [{"id": "U0", "slug": "u", "status": "pending"}]}), encoding="utf-8")
    loop = REPO / "shared" / "scripts" / "lib" / "autonomous_loop.py"
    r = subprocess.run([sys.executable, str(loop), "init", "--state", str(path), "--units-from", str(units), "--kind", "sub_iterate"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "resumed" in r.stdout
    cli = subprocess.run([sys.executable, str(REPO / "shared" / "scripts" / "lib" / "gate_hold.py"), "status", "--state", str(path)],
                         capture_output=True, text=True, timeout=120)
    assert cli.returncode == 0 and json.loads(cli.stdout)["hold"] == before


@pytest.mark.covers("FR-01.27/AC82")
def test_the_exit_code_table_and_the_reference_branch_exist():
    table = (REFS / "campaign-dependency-graphs.md").read_text(encoding="utf-8")
    assert any(ln.startswith("| `7`") and "gate_hold" in ln and "campaign-step-gate-hold.md" in ln for ln in table.splitlines())
    mode = (REFS / "campaign-mode.md").read_text(encoding="utf-8")
    assert "exit 7" in mode and "campaign-step-gate-hold.md" in mode
    ref = (REFS / "campaign-step-gate-hold.md").read_text(encoding="utf-8")
    for needle in ("exits **7**", "Do NOT run `campaign_drain.py`", "release", "age", "gate_hold.py clear"):
        assert needle in ref


@pytest.mark.covers("FR-01.27/AC82")
def test_the_cli_sets_and_clears_the_hold_for_the_recovery_path(tmp_path):
    path = _state(tmp_path)
    tool = str(REPO / "shared" / "scripts" / "lib" / "gate_hold.py")

    def run(*args):
        return subprocess.run([sys.executable, tool, *args, "--state", str(path)], capture_output=True, text=True, timeout=120)

    assert run("set", "--campaign", "dfp-x").returncode == 0 and _read(path)["gate_hold"]["campaign"] == "dfp-x"
    assert run("clear", "--reason", "abandoned at the gate").returncode == 0 and "gate_hold" not in _read(path)
    assert run("clear", "--reason", "again").returncode == 1   # nothing to clear


def _finalize(path: Path) -> int:
    from lib.autonomous_loop import cmd_finalize
    return cmd_finalize(argparse.Namespace(state=str(path)))


@pytest.mark.covers("FR-01.27/AC82")
def test_finalize_refuses_under_a_hold_with_the_distinct_code_and_leaves_the_state_alone(tmp_path, capsys):
    path = _state(tmp_path)
    claimed = _read(path)
    claimed["units"][0]["attempt_id"] = "a0"   # a unit that went through a claim: finalize takes the strict sub_iterate branch
    path.write_text(json.dumps(claimed), encoding="utf-8")
    gate_hold.set_hold(path, campaign="c")
    before = _read(path)
    assert _finalize(path) == gate_hold.GATE_HOLD_EXIT
    assert "gate_hold" in capsys.readouterr().err and _read(path) == before and "finalized" not in before
    gate_hold.clear_hold(path, reason="operator abandoned the campaign")
    assert _finalize(path) == 0 and _read(path)["finalized"] is True   # without the hold, finalize works as before


@pytest.mark.covers("FR-01.27/AC82")
def test_a_t0_with_an_unconfirmed_merge_is_reported_as_such_and_the_code_sets_agree(tmp_path):
    from held_merge_reconciliation import RECONCILABLE_REASON_CODES
    path = _state(tmp_path)
    state = _read(path)
    state["units"][0].update(status="held", reason_code=sorted(RECONCILABLE_REASON_CODES)[0])
    path.write_text(json.dumps(state), encoding="utf-8")
    gate_hold.set_hold(path, campaign="c")
    assert gate_hold.hold_report(_read(path))["merge_unconfirmed"] == ["U0"]
    merged = _state(tmp_path / "m")
    gate_hold.set_hold(merged, campaign="c")
    assert gate_hold.hold_report(_read(merged))["merge_unconfirmed"] == []
