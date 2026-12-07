"""The panel unit Tq in the campaign loop (campaign dfp-binding, G12): init, the claim order, the gate hold, ``extend`` and the spawn guard."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "hooks"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_campaign as cc  # noqa: E402
import conversion_report as rep  # noqa: E402
import runner_spawn_guard as guard  # noqa: E402
from _conversion_campaign_helpers import make_repo  # noqa: E402
from _conversion_extend_helpers import campaign_dir, merge_t0, state_path, write_answers, write_t0_outputs  # noqa: E402
from lib import gate_hold  # noqa: E402
from test_conversion_extend import CONFIRM, _claim, _read, _refused  # noqa: E402,F401

pytestmark = pytest.mark.covers("FR-01.11/AC110")


@pytest.fixture(autouse=True)
def _cluster_report(monkeypatch):
    import tools.fr_cluster_report as fcr
    monkeypatch.setattr(fcr, "build_report", lambda r: [{"fr": "FR-01.18", "verdict": "no", "ac_count": 8, "reason": "whole"}])


def _setup(tmp_path, *, merged=True, legacy=False):
    root = tmp_path / "campaign-dfp-grade"
    d = make_repo(root, with_remote=True)
    assert cc.main(["init", "grade", "--repo-root", str(root), "--json"]) == 0
    if legacy:   # a loop from before the panel: no stamp, no Tq row
        (campaign_dir(root) / cc.cunits.PANEL_MARKER).unlink()
        st = _read(state_path(root))
        st["units"] = [u for u in st["units"] if u["id"] != "Tq"]
        state_path(root).write_text(json.dumps(st), encoding="utf-8")
    write_t0_outputs(root, d)
    if merged:
        merge_t0(root)
    return root, root / "plugins" / "shipwright-grade" / "conversion_definition.json"


def _extend(root):
    return cc.main(["extend", "grade", "--repo-root", str(root), *CONFIRM])


def _set(root, tq=None, drop=False, **fields):
    st = _read(state_path(root))
    for u in st["units"]:
        if u["id"] == "Tq":
            u.update(fields)
    state_path(root).write_text(json.dumps(st), encoding="utf-8")


def test_the_markers_and_the_unit_are_the_ones_the_readers_expect():
    assert cc.cunits.PANEL_MARKER == "panel_version.json" and cc.cunits.PANEL_UNIT == "Tq" and gate_hold.PANEL_UNIT == "Tq"


def test_init_writes_t0_then_tq_with_the_stamp_and_a_scope_naming_the_commands(tmp_path):
    root, _ = _setup(tmp_path, merged=False)
    cdir = campaign_dir(root)
    assert json.loads((cdir / "panel_version.json").read_text(encoding="utf-8")) == {"panel_version": 1}
    units = json.loads((cdir / "UNITS.json").read_text(encoding="utf-8"))
    assert [u["id"] for u in units] == ["T0", "Tq"] and units[1]["depends_on"] == ["T0"] and units[1]["complexity"] == "small"
    for word in ("conversion_panel.py", "prepare", "dossiers", "external", "finish", "panel.json"):
        assert word in units[1]["scope"]


def test_tq_is_claimable_only_after_t0_merged(tmp_path):
    root, _ = _setup(tmp_path, merged=False)
    assert [c["id"] for c in json.loads(_claim(root).stdout)["claimed"]] == ["T0"]


def test_the_gate_holds_only_after_tq_too_and_a_failed_tq_holds_with_panel_not_run(tmp_path):
    root, _ = _setup(tmp_path, merged=False)
    st = _read(state_path(root))
    st["units"][0]["status"] = "merged"
    assert gate_hold.hold_report(st) is None   # Tq still open: the gate document waits for the panel
    st["units"][1]["status"] = "failed"
    rpt = gate_hold.hold_report(st)
    assert rpt["gate_hold"] is True and rpt["panel_not_run"] is True and rpt["merge_unconfirmed"] == []
    st["units"][1]["status"] = "merged"
    rpt = gate_hold.hold_report(st)
    assert rpt["gate_hold"] is True and not rpt["panel_not_run"]


def test_extend_refuses_while_tq_is_unmerged_and_a_merged_tq_without_a_record(tmp_path, capsys):
    root, definition = _setup(tmp_path)
    write_answers(root, rep, definition)
    _set(root, status="running", merged_commit=None)
    assert "Tq" in _refused(root, capsys)
    sha = _read(state_path(root))["units"][0]["merged_commit"]
    _set(root, status="merged", merged_commit=sha)
    (root / ".shipwright/planning/campaigns/dfp-grade-t0/panel.json").unlink()
    assert "no record" in _refused(root, capsys) or "missing" in capsys.readouterr().err


def test_a_merged_tq_whose_commit_this_worktree_does_not_hold_is_refused(tmp_path, capsys):
    root, definition = _setup(tmp_path)
    write_answers(root, rep, definition)
    _set(root, merged_commit="0" * 40)
    assert "does not hold" in _refused(root, capsys)


def test_a_failed_tq_lets_extend_go_on_with_panel_not_run(tmp_path, capsys):
    root, definition = _setup(tmp_path)
    _set(root, status="failed", merged_commit=None)
    (root / ".shipwright/planning/campaigns/dfp-grade-t0/panel.json").unlink()
    write_answers(root, rep, definition)
    capsys.readouterr()
    assert _extend(root) == 0


def test_a_loop_from_before_the_panel_extends_without_it(tmp_path, capsys):
    root, definition = _setup(tmp_path, legacy=True)
    write_answers(root, rep, definition)
    capsys.readouterr()
    assert _extend(root) == 0 and "Tq" not in [u["id"] for u in _read(state_path(root))["units"]]


def test_a_test_removal_unit_is_refused_for_a_loop_without_the_stamps_or_tq(tmp_path):
    removal_problem = cc.cextend.removal_problem
    root, _ = _setup(tmp_path, merged=False)
    cdir, st = campaign_dir(root), _read(state_path(root))
    wt = [{"id": "Wt-1"}]
    assert removal_problem([{"id": "T1"}], cdir, st) is None and removal_problem(wt, cdir, st) is None
    (cdir / "panel_version.json").unlink()
    assert "never extended with a test removal" in removal_problem(wt, cdir, st)
    (cdir / "panel_version.json").write_text("{}", encoding="utf-8")
    (cdir / "binding_version.json").unlink()
    assert removal_problem(wt, cdir, st)
    (cdir / "binding_version.json").write_text("{}", encoding="utf-8")
    st["units"] = [u for u in st["units"] if u["id"] != "Tq"]
    assert removal_problem(wt, cdir, st)


def test_the_spawn_guard_lets_a_runner_spawn_the_panel_voice_up_to_its_own_cap():
    assert "panel-voice" in guard.ALLOWED and guard.MAX_SPAWNS["panel-voice"] > guard.MAX_SPAWNS_PER_TYPE

def test_a_record_edited_after_tq_merged_is_refused_even_when_it_is_still_sound(tmp_path, capsys):
    root, definition = _setup(tmp_path)
    write_answers(root, rep, definition)
    path = root / ".shipwright/planning/campaigns/dfp-grade-t0/panel.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec["plugin"] = "edited"   # still a sound record, but not the one that merged
    path.write_text(json.dumps(rec), encoding="utf-8")
    assert "differs from the one Tq merged" in _refused(root, capsys)

def test_a_merged_record_with_non_ascii_text_still_compares_equal(tmp_path):
    from _conversion_campaign_helpers import git
    root, definition = _setup(tmp_path, merged=False)
    path = root / ".shipwright/planning/campaigns/dfp-grade-t0/panel.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec["plugin"] = "grade \u2014 \u00e4\u00f6"   # an em dash and umlauts, as voices write them
    path.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    git(root, "add", "-f", str(path))
    git(root, "commit", "-q", "-m", "panel record")
    git(root, "push", "-q", "origin", "main")
    merge_t0(root)
    write_answers(root, rep, definition)
    assert _extend(root) == 0


def test_a_malformed_record_is_a_refusal_not_a_traceback():
    from lib.conversion_panel_record import verify
    for bad in ({"version": 1, "candidates": {"a": 5}, "answers": []}, {"version": 1, "candidates": {}, "answers": [{"voice": ["x"], "test": ["y"]}]},
                {"version": 1, "candidates": {"a": {"eligible": True}}, "answers": [], "resolved": {"a": {"outcome": "remove"}, "b": 3}}):
        assert verify(bad)

def test_a_failed_tq_with_a_record_lying_around_is_refused(tmp_path, capsys):
    root, definition = _setup(tmp_path)
    _set(root, status="failed", merged_commit=None)   # the record of an attempt that never merged is still on disk
    write_answers(root, rep, definition)
    assert "ended without a merge" in _refused(root, capsys)


def test_a_removal_unit_for_a_legacy_loop_is_refused_before_anything_is_written(tmp_path, capsys, monkeypatch):
    root, definition = _setup(tmp_path, legacy=True)
    write_answers(root, rep, definition)
    monkeypatch.setattr(cc.cextend.eunits, "units_after_gate", lambda *a, **k: [{"id": "Wt-1", "depends_on": []}])
    before = sorted(p.name for p in campaign_dir(root).iterdir())
    assert "never extended with a test removal" in _refused(root, capsys)
    assert sorted(p.name for p in campaign_dir(root).iterdir()) == before   # no copy, no record, no lock


@pytest.mark.covers("FR-01.11/AC110")
def test_the_panel_voice_agent_has_no_tools_and_the_unit_text_hands_it_the_prompt_inline():
    text = (Path(__file__).resolve().parents[1] / "agents" / "panel-voice.md").read_text(encoding="utf-8")
    head = text.split("---")[1]
    # an EMPTY allow list is the documented way to launch with no tools; a list naming only tools the session lacks (TodoWrite was one) is refused at spawn
    assert "\ntools: []\n" in head and "\nomitClaudeMd: true\n" in head and "\nmodel: inherit\n" in head
    denied = [x.strip() for x in head.split("disallowedTools:")[1].split("\n")[0].split(",")]
    for tool in ("Read", "Write", "Edit", "Bash", "PowerShell", "Monitor", "Glob", "Grep", "WebFetch", "WebSearch", "Agent", "Task", "SendMessage", "Skill",
                 "ToolSearch", "mcp__*"):   # the backstop should the empty list ever be read as "inherit"
        assert tool in denied
    assert "SubagentHandback" in text.split("---", 2)[2] and "SubagentHandback" not in denied   # auto mode grants it anyway: the reply goes through it
    scope = json.loads((Path(__file__).resolve().parent / "fixtures" / "conversion_campaign" / "units_grade.json").read_text(encoding="utf-8"))
    assert "pasted inline" in [u for u in scope if u["id"] == "Tq"][0]["scope"]
