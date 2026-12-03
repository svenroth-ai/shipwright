"""Appending units to a running campaign loop (campaign dfp-generator, G8): ``lib.add_units`` and the ``loop_claim.py add-units`` command."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lib import add_units as au
from lib.gate_hold import set_hold
from lib.loop_claim import cmd_next_batch
from lib.loop_state import is_unit_ready

LOOP_CLAIM = Path(__file__).resolve().parents[1] / "scripts" / "lib" / "loop_claim.py"
CAMPAIGN = "dfp-x"
MD = ("---\ncampaign: dfp-x\nstatus: draft\n---\n\n# Campaign: dfp-x\n\n## Sub-Iterates\n\n| ID | Slug | Title | Status | Depends On |\n|---|---|---|---|---|\n"
      "| T0 | inventory | Inventory | pending |  |\n\n## Notes\n\nkeep me\n")


def _row(uid: str, status: str = "merged", **extra) -> dict:
    return {"id": uid, "spec_path": "", "status": status, "attempt": 0, "depends_on": [], "merged_commit": "abc" if status == "merged" else None, **extra}


def _campaign(tmp_path: Path, rows=None, **state_extra) -> tuple[Path, Path]:
    """A loop with T0 merged under a gate hold, and the campaign directory the stores live in."""
    root = tmp_path / "wt"
    cdir = root / ".shipwright" / "planning" / "iterate" / "campaigns" / CAMPAIGN
    (cdir / "sub-iterates").mkdir(parents=True)
    (cdir / "campaign.md").write_text(MD, encoding="utf-8")
    (cdir / "sub-iterates" / "T0-inventory.md").write_text("# T0\n", encoding="utf-8")
    t0 = {"id": "T0", "slug": "inventory", "spec_path": f".shipwright/planning/iterate/campaigns/{CAMPAIGN}/sub-iterates/T0-inventory.md", "status": "complete", "depends_on": [], "merged_commit": None}
    (cdir / "status.json").write_text(json.dumps({"campaign": CAMPAIGN, "status": "complete", "branch_strategy": "serial", "sub_iterates": [t0, *[{**t0, "id": r["id"], "slug": r["id"].lower(), "spec_path": t0["spec_path"].replace("T0-inventory", r["id"] + "-" + r["id"].lower())} for r in (rows or []) if r["id"] != "T0"]]}, indent=2), encoding="utf-8")
    state = root / ".shipwright" / "loop_state.json"
    state.write_text(json.dumps({"loop_id": "l1", "kind": "sub_iterate", "branch_strategy": "independent", "units": rows or [_row("T0")], **state_extra}), encoding="utf-8")
    if not state_extra.get("finalized"):
        set_hold(state, campaign=CAMPAIGN)
    return state, cdir


def unit(uid: str, deps=None, slug: str | None = None) -> dict:
    return {"id": uid, "slug": slug or uid.lower(), "title": f"Title of {uid}", "depends_on": deps if deps is not None else ["T0"], "spec": f"# Sub-Iterate: {uid}\n"}


def _bytes(state: Path, cdir: Path) -> dict:
    files = [state, cdir / "status.json", cdir / "campaign.md", *sorted((cdir / "sub-iterates").glob("*.md"))]
    return {str(p): p.read_bytes() for p in files}


def _md_ids(cdir: Path) -> list[str]:
    rows = [ln for ln in (cdir / "campaign.md").read_text(encoding="utf-8").splitlines() if ln.startswith("| ") and not ln.startswith(("| ID", "|---"))]
    return [r.split("|")[1].strip() for r in rows]


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.covers("FR-01.11/AC85")
def test_append_to_a_running_loop_adds_units_clears_the_hold_and_reactivates(tmp_path):
    state, cdir = _campaign(tmp_path, [_row("T0"), _row("T9", "running", attempt_id="l1-T9-a0")])
    out = au.add_units(state, cdir, [unit("T1"), unit("Tz", ["T1"])], clear_gate_hold="gate 1 answered")
    assert out["added"] == ["T1", "Tz"] and out["campaign_status"] == "active" and out["gate_hold_cleared"]["cleared_because"] == "gate 1 answered"
    st = _read(state)
    assert [u["id"] for u in st["units"]] == ["T0", "T9", "T1", "Tz"] and "gate_hold" not in st and st["gate_hold_history"][0]["campaign"] == CAMPAIGN
    assert st["units"][1]["status"] == "running" and st["units"][1]["attempt_id"] == "l1-T9-a0"   # the running unit is untouched
    new = st["units"][2]
    assert (new["status"], new["attempt"], new.get("attempt_id"), new["depends_on"], new["merged_commit"]) == ("pending", 0, None, ["T0"], None)
    assert st["units"][3]["depends_on"] == ["T1"] and st["units_appended"][0]["ids"] == ["T1", "Tz"]


@pytest.mark.covers("FR-01.11/AC85")
def test_a_new_unit_is_claimable_by_next_batch(tmp_path, capsys):
    state, cdir = _campaign(tmp_path)
    au.add_units(state, cdir, [unit("T1", [])], clear_gate_hold="r")
    rc = cmd_next_batch(argparse.Namespace(state=str(state), max_parallel=2, campaign_worktree=None))
    assert rc == 0 and [c["id"] for c in json.loads(capsys.readouterr().out)["claimed"]] == ["T1"]


@pytest.mark.covers("FR-01.11/AC85")
@pytest.mark.parametrize("units, rows, extra, why", [
    ([unit("T9")], [_row("T0"), _row("T9", "running", attempt_id="l1-T9-a0")], {}, "already claimed or finished"),
    ([unit("T9")], [_row("T0"), _row("T9", "merged")], {}, "already claimed or finished"),
    ([unit("T9")], [_row("T0"), _row("T9", "pending")], {}, "already in the loop"),
    ([unit("t0", [])], None, {}, "already"),                                                 # case-folded duplicate of T0
    ([unit("A"), unit("a", ["T0"])], None, {}, "collide when case-folded"),
    ([unit("T1"), unit("T1", slug="other")], None, {}, "duplicate"),
    ([unit("A", ["B"]), unit("B", ["A"])], None, {}, "cycle"),
    ([unit("A", ["A"])], None, {}, "depends on itself"),
    ([unit("A", ["Nope"])], None, {}, "unknown id"),
    ([unit("A")], None, {"finalized": True}, "finalized"),
    ([unit("A")], None, {"kind": "section"}, "sub_iterate"),
    ([{**unit("A"), "status": "merged"}], None, {}, "forbidden field"),
    ([{**unit("A"), "attempt_id": "x"}], None, {}, "forbidden field"),
    ([{**unit("A"), "depends_on": "T0"}], None, {}, "list of string ids"),
    ([unit("../x")], None, {}, "charset"),
    ([], None, {}, "non-empty"),
])
def test_refusals_write_nothing(tmp_path, units, rows, extra, why):
    state, cdir = _campaign(tmp_path, rows, **{k: v for k, v in extra.items() if k == "finalized"})
    if "kind" in extra:
        s = _read(state)
        s["kind"] = extra["kind"]
        state.write_text(json.dumps(s), encoding="utf-8")
    before = _bytes(state, cdir)
    with pytest.raises(au.Refused, match=why):
        au.add_units(state, cdir, units, clear_gate_hold="r")
    assert _bytes(state, cdir) == before


@pytest.mark.covers("FR-01.11/AC85")
def test_a_wave_unit_stays_blocked_until_tz_is_merged(tmp_path, capsys):
    state, cdir = _campaign(tmp_path)
    au.add_units(state, cdir, [unit("Tz", []), unit("Wf-F-01", ["Tz"])], clear_gate_hold="r")

    def batch() -> tuple[int, list[str]]:
        rc = cmd_next_batch(argparse.Namespace(state=str(state), max_parallel=4, campaign_worktree=None))
        return rc, [c["id"] for c in json.loads(capsys.readouterr().out)["claimed"]]

    assert batch() == (0, ["Tz"])   # the wave unit is not in the first batch
    assert batch() == (4, [])       # Tz is claimed, not merged: the wave unit is blocked (stalled, not done)
    st = _read(state)
    wave = next(u for u in st["units"] if u["id"] == "Wf-F-01")
    assert wave["depends_on"] == ["Tz"] and not is_unit_ready(wave, st["units"])
    next(u for u in st["units"] if u["id"] == "Tz").update(status="merged", merged_commit="def")
    assert is_unit_ready(wave, st["units"])


@pytest.mark.covers("FR-01.11/AC86")
def test_the_three_stores_agree_after_an_append(tmp_path):
    state, cdir = _campaign(tmp_path)
    au.add_units(state, cdir, [unit("T1"), unit("Tp", ["T1"], slug="promises")], clear_gate_hold="r")
    ids = ["T0", "T1", "Tp"]
    assert [u["id"] for u in _read(state)["units"]] == ids
    status = _read(cdir / "status.json")
    assert [r["id"] for r in status["sub_iterates"]] == ids and status["status"] == "active"
    assert _md_ids(cdir) == ids and "keep me" in (cdir / "campaign.md").read_text(encoding="utf-8")   # rows land inside the table, the text after it survives
    for r in status["sub_iterates"][1:]:
        assert (cdir.parents[3].parent / r["spec_path"]).is_file()
    assert [p.name for p in sorted((cdir / "sub-iterates").glob("*.md"))] == ["T0-inventory.md", "T1-t1.md", "Tp-promises.md"]
    assert status["sub_iterates"][2]["depends_on"] == ["T1"] and status["sub_iterates"][2]["status"] == "pending"


@pytest.mark.covers("FR-01.11/AC87")
@pytest.mark.parametrize("fail_on", ["spec", "campaign.md", "status.json", "loop_state.json"])
def test_an_interrupted_append_leaves_no_claimable_half_unit_and_a_retry_heals(tmp_path, monkeypatch, fail_on):
    state, cdir = _campaign(tmp_path)
    real = au._write_atomic

    def crash(path, text):
        name = path.name
        if (fail_on == "spec" and path.parent.name == "sub-iterates") or name == fail_on:
            raise OSError("simulated crash")
        real(path, text)

    monkeypatch.setattr(au, "_write_atomic", crash)
    with pytest.raises(OSError, match="simulated"):
        au.add_units(state, cdir, [unit("T1"), unit("Tp", ["T1"])], clear_gate_hold="r")
    st = _read(state)
    assert [u["id"] for u in st["units"]] == ["T0"] and "gate_hold" in st   # the loop never saw a half unit; the hold is still set
    for p in cdir.rglob("*"):   # no torn file: every JSON still parses
        if p.suffix == ".json":
            json.loads(p.read_text(encoding="utf-8"))
    monkeypatch.setattr(au, "_write_atomic", real)
    assert cmd_next_batch(argparse.Namespace(state=str(state), max_parallel=2, campaign_worktree=None)) == 7   # a claim in between sees the old loop and the hold
    au.add_units(state, cdir, [unit("T1"), unit("Tp", ["T1"])], clear_gate_hold="r")   # the retry heals what the crash left
    assert [u["id"] for u in _read(state)["units"]] == ["T0", "T1", "Tp"]
    assert [r["id"] for r in _read(cdir / "status.json")["sub_iterates"]] == ["T0", "T1", "Tp"] and _md_ids(cdir) == ["T0", "T1", "Tp"]


@pytest.mark.covers("FR-01.11/AC86")
def test_a_status_row_that_disagrees_is_refused_not_overwritten(tmp_path):
    state, cdir = _campaign(tmp_path)
    s = _read(cdir / "status.json")
    s["sub_iterates"].append({"id": "T1", "slug": "other", "depends_on": []})
    (cdir / "status.json").write_text(json.dumps(s), encoding="utf-8")
    before = _bytes(state, cdir)
    with pytest.raises(au.Refused, match="different row"):
        au.add_units(state, cdir, [unit("T1")], clear_gate_hold="r")
    assert _bytes(state, cdir) == before
    (cdir / "sub-iterates" / "T2-t2.md").write_text("someone else's text", encoding="utf-8")
    with pytest.raises(au.Refused, match="other content"):
        au.add_units(state, cdir, [unit("T2")])


@pytest.mark.covers("FR-01.11/AC85")
def test_without_a_hold_reason_the_hold_stays_and_a_missing_hold_is_not_an_error(tmp_path):
    state, cdir = _campaign(tmp_path)
    au.add_units(state, cdir, [unit("T1")])
    assert "gate_hold" in _read(state)
    s = _read(state)
    del s["gate_hold"]
    state.write_text(json.dumps(s), encoding="utf-8")
    before = _bytes(state, cdir)
    with pytest.raises(au.Refused, match="no gate hold"):   # asking to clear a hold that is not there is refused before the first write
        au.add_units(state, cdir, [unit("T2")], clear_gate_hold="r")
    assert _bytes(state, cdir) == before


def _cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(LOOP_CLAIM), "add-units", *args], capture_output=True, text=True, timeout=120)


@pytest.mark.covers("FR-01.11/AC85")
def test_the_loop_claim_command_appends_and_refuses(tmp_path):
    state, cdir = _campaign(tmp_path)
    f = tmp_path / "units.json"
    f.write_text(json.dumps({"units": [unit("T1")]}), encoding="utf-8")
    r = _cli("--state", str(state), "--campaign-dir", str(cdir), "--units-from", str(f), "--clear-gate-hold", "gate 1")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["added"] == ["T1"] and [u["id"] for u in _read(state)["units"]] == ["T0", "T1"]
    again = _cli("--state", str(state), "--campaign-dir", str(cdir), "--units-from", str(f))
    assert again.returncode == 1 and "refused, nothing written" in again.stderr
    bad = _cli("--state", str(state), "--campaign-dir", str(cdir), "--units-from", str(tmp_path / "missing.json"))
    assert bad.returncode == 1


@pytest.mark.covers("FR-01.11/AC86")
def test_the_status_lock_follows_the_campaign_layout(tmp_path):
    state, cdir = _campaign(tmp_path)
    assert au.loop_lock_for(cdir) == state.parent / "loop.lock"
    assert au.loop_lock_for(tmp_path / "elsewhere") is None
    with au.status_lock(tmp_path / "elsewhere"):
        pass
    other = tmp_path / "elsewhere" / "loop_state.json"
    other.parent.mkdir()
    other.write_bytes(state.read_bytes())
    with pytest.raises(au.Refused, match="do not share one loop.lock"):
        au.add_units(other, cdir, [unit("T1")])


@pytest.mark.covers("FR-01.11/AC86")
def test_a_title_with_exotic_line_breaks_stays_one_table_row_and_a_crlf_spec_retries_clean(tmp_path):
    state, cdir = _campaign(tmp_path)
    u = {**unit("T1"), "title": "a\u2028b\x0bc|d", "spec": "# one\r\ntwo\r\n"}
    au.add_units(state, cdir, [u])
    assert _md_ids(cdir) == ["T0", "T1"]
    assert (cdir / "sub-iterates" / "T1-t1.md").read_bytes() == b"# one\ntwo\n"
    s = _read(state)
    s["units"].pop()
    s["gate_hold"] = {"gate": "gate-1", "campaign": CAMPAIGN, "set_at": "2026-01-01T00:00:00+00:00"}
    state.write_text(json.dumps(s), encoding="utf-8")
    au.add_units(state, cdir, [u])   # the leftover rows and the spec are identical: the retry completes
    assert [x["id"] for x in _read(state)["units"]] == ["T0", "T1"] and _md_ids(cdir) == ["T0", "T1"]


@pytest.mark.covers("FR-01.11/AC86")
def test_a_sibling_campaign_directory_under_the_same_lock_is_refused_and_nothing_changes(tmp_path):
    state, cdir = _campaign(tmp_path)
    sib = cdir.parent / "dfp-other"
    shutil.copytree(cdir, sib)
    st = _read(sib / "status.json")
    st["sub_iterates"][0]["spec_path"] = ".shipwright/planning/iterate/campaigns/dfp-other/sub-iterates/T0-inventory.md"
    (sib / "status.json").write_text(json.dumps(st), encoding="utf-8")
    before = _bytes(state, sib)
    with pytest.raises(au.Refused, match="gate hold belongs to campaign"):
        au.add_units(state, sib, [unit("T1")])
    assert _bytes(state, sib) == before and _read(state).get("gate_hold")


@pytest.mark.covers("FR-01.11/AC86")
def test_leftover_rows_with_other_content_are_refused_in_campaign_md_and_in_status_json(tmp_path):
    state, cdir = _campaign(tmp_path)
    md = cdir / "campaign.md"
    row = "| T1 | t1 | Another title | pending | T0 |"
    t0_row = "| T0 | inventory | Inventory | pending |  |" + chr(10)
    md.write_text(md.read_text(encoding="utf-8").replace(t0_row, t0_row + row + chr(10)), encoding="utf-8")
    with pytest.raises(au.Refused, match="campaign.md already holds a different row"):
        au.add_units(state, cdir, [unit("T1")])
    state2, cdir2 = _campaign(tmp_path / "b")
    st = _read(cdir2 / "status.json")
    st["sub_iterates"].append(au._status_row(unit("T1"), CAMPAIGN) | {"spec_path": "elsewhere.md"})
    (cdir2 / "status.json").write_text(json.dumps(st), encoding="utf-8")
    with pytest.raises(au.Refused, match="status.json already holds a different row"):
        au.add_units(state2, cdir2, [unit("T1")])
    st["sub_iterates"][-1] = au._status_row(unit("T1"), CAMPAIGN) | {"status": "complete"}
    (cdir2 / "status.json").write_text(json.dumps(st), encoding="utf-8")
    with pytest.raises(au.Refused, match="status.json already holds a different row"):
        au.add_units(state2, cdir2, [unit("T1")])


@pytest.mark.covers("FR-01.11/AC86")
def test_a_leftover_spec_that_is_not_utf8_is_refused_and_a_failing_require_check_writes_nothing(tmp_path):
    state, cdir = _campaign(tmp_path)
    (cdir / "sub-iterates" / "T1-t1.md").write_bytes(bytes([255, 254]) + b" not text")
    with pytest.raises(au.Refused, match="exists with other content"):
        au.add_units(state, cdir, [unit("T1")])
    (cdir / "sub-iterates" / "T1-t1.md").unlink()
    before = _bytes(state, cdir)
    with pytest.raises(au.Refused, match="not ready"):
        au.add_units(state, cdir, [unit("T1")], require=lambda st: "not ready")
    assert _bytes(state, cdir) == before
