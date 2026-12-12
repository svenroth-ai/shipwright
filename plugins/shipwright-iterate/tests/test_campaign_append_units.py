"""Appended units look exactly like initialised ones, and ``update-status`` and an append lose no update (campaign dfp-generator, G8)."""

from __future__ import annotations

import json
import time
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TOOLS = Path(__file__).resolve().parents[1] / "scripts" / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS.parent / "lib"))
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

import conversion_extend_units as eunits  # noqa: E402
from campaign_init import init_campaign  # noqa: E402
from campaign_unit_spec import render_unit_spec  # noqa: E402
from lib import add_units as au  # noqa: E402
from lib.file_lock import file_lock  # noqa: E402

SLUG = "c1"
LOOP = ROOT / "shared" / "scripts" / "lib" / "autonomous_loop.py"


def _units(n: int, deps_of_last=None) -> list[dict]:
    return [{"id": f"U{i}", "slug": f"unit-{i}", "title": f"Unit | {i}", "scope": f"scope {i}", "complexity": "medium",
             "depends_on": (deps_of_last or []) if i == n - 1 else []} for i in range(n)]


def _spec_of(si: dict) -> dict:
    return {"id": si["id"], "slug": si["slug"], "title": si["title"], "depends_on": si["depends_on"], "spec": render_unit_spec(si)}


def _start(root: Path, units: list[dict]) -> tuple[Path, Path]:
    written = init_campaign(root, SLUG, "intent", units, "serial")
    state = root / ".shipwright" / "loop_state.json"
    r = subprocess.run([sys.executable, str(LOOP), "init", "--state", str(state), "--units-from", written["status_path"], "--kind", "sub_iterate",
                        "--branch-strategy", "serial", "--root-session-id", "s"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return state, Path(written["campaign_dir"])


@pytest.mark.covers("FR-01.11/AC86")
def test_an_appended_unit_is_byte_for_byte_what_init_writes(tmp_path):
    both = _units(3, ["U0"])
    whole, wdir = _start(tmp_path / "whole", both)
    part, pdir = _start(tmp_path / "part", both[:2])
    au.add_units(part, pdir, [_spec_of(both[2])])
    strip = re.compile(r"^created(_at)?: .*$", re.M)

    def norm(path: Path) -> str:
        text = path.read_text(encoding="utf-8")
        return strip.sub("", re.sub(r'"created_at": "[^"]*"', '"created_at": ""', text))

    for name in ("status.json", "campaign.md"):
        assert norm(wdir / name) == norm(pdir / name), name
    for f in (wdir / "sub-iterates").iterdir():
        assert (pdir / "sub-iterates" / f.name).read_text(encoding="utf-8") == f.read_text(encoding="utf-8")
    whole_rows = json.loads(whole.read_text(encoding="utf-8"))["units"]
    part_rows = json.loads(part.read_text(encoding="utf-8"))["units"]
    assert whole_rows == part_rows   # the loop rows have the shape the loop writes at init


@pytest.mark.covers("FR-01.11/AC86")
def test_concurrent_update_status_and_append_lose_no_update(tmp_path):
    n = 6
    state, cdir = _start(tmp_path, _units(n))
    with file_lock(state.parent / "loop.lock", timeout_seconds=30):   # the loop's lock is held: every update-status must WAIT for it
        procs = [subprocess.Popen([sys.executable, str(TOOLS / "campaign_progress.py"), "update-status", "--campaign-dir", str(cdir), "--sub-iterate-id", f"U{i}",
                                   "--status", "complete", "--commit", f"c{i}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE) for i in range(n)]
        time.sleep(3)
        assert all(p.poll() is None for p in procs), "an update-status finished while loop.lock was held: it does not take the lock"
    extra = [{"id": f"X{i}", "slug": f"extra-{i}", "title": f"x{i}", "depends_on": ["U0"], "spec": "# x\n"} for i in range(3)]
    for batch in ([extra[0]], [extra[1]], [extra[2]]):   # three appends racing the six updates, which are released together
        au.add_units(state, cdir, batch)
    for p in procs:
        _, err = p.communicate(timeout=120)
        assert p.returncode == 0, err.decode()
    rows = {r["id"]: r for r in json.loads((cdir / "status.json").read_text(encoding="utf-8"))["sub_iterates"]}
    assert all(rows[f"U{i}"]["status"] == "complete" and rows[f"U{i}"]["commit"] == f"c{i}" for i in range(n))   # no status update was overwritten
    assert all(rows[f"X{i}"]["status"] == "pending" for i in range(3))   # and no appended row was dropped
    assert [u["id"] for u in json.loads(state.read_text(encoding="utf-8"))["units"]] == [f"U{i}" for i in range(n)] + [f"X{i}" for i in range(3)]


@pytest.mark.covers("FR-01.11/AC86")
def test_update_status_reactivates_nothing_by_itself_but_the_append_does(tmp_path):
    state, cdir = _start(tmp_path, _units(1))
    subprocess.run([sys.executable, str(TOOLS / "campaign_progress.py"), "update-status", "--campaign-dir", str(cdir), "--sub-iterate-id", "U0", "--status", "complete"],
                   check=True, capture_output=True)
    assert json.loads((cdir / "status.json").read_text(encoding="utf-8"))["status"] == "complete"   # the last unit is done: the campaign is marked complete
    out = au.add_units(state, cdir, [{"id": "X0", "slug": "x", "title": "x", "depends_on": ["U0"], "spec": "# x\n"}])
    assert out["campaign_status"] == "active"


@pytest.mark.covers("FR-01.27/AC88")
def test_the_unit_builder_orders_units_and_quotes_free_text():
    d = {"plugin": "shipwright-x", "scenarios": [{"id": "S1"}], "findings_file": "f.md", "unit_profile": "full"}
    inv = {"sections": [{"target": "cli:b"}, {"target": "keep", "parts": [{"target": "cli:a"}, {"target": "cli:b"}]}], "subprocess_map": [{"id": "gh", "plan": "seam"}]}
    dec = {"findings": {"F-01": "fix", "F-02": "later", "F-03": "nothing"},
           "weight": {"W-01": {"entry": "e1", "do": "remove_if_tp_test", "tp_test": "t::x"}, "W-02": {"entry": "e2", "do": "later"}, "W-03": {"entry": "e3", "do": "write_promise"}}}
    units = eunits.units_after_gate(d, "dfp-x", "plugins/x/conversion_definition.json", inv, dec, "line one\nline two")
    deps = {u["id"]: u["depends_on"] for u in units}
    assert [u["id"] for u in units] == ["Ts", "T1", "Tp", "T2", "T3", "Tw", "Tr", "Tz", "Wf-F-01", "Ww-W-01", "Ww-W-03"]
    assert deps["T2"] == ["Tp"] and deps["T3"] == ["T2"] and deps["Wf-F-01"] == deps["Ww-W-01"] == deps["Ww-W-03"] == ["Tz"]
    specs = {u["id"]: u["spec"] for u in units}
    assert "> line one\n> line two" in specs["Tp"] and "`t::x`" in specs["Ww-W-01"] and "Complexity: medium" in specs["Tz"]
    assert eunits.extraction_blocks(inv) == ["a", "b"] and eunits.needs_seams({"subprocess_map": [{"id": "g", "plan": "offline"}]}) == []
    assert eunits.slug_part("F-01 x!") == "f-01-x"


@pytest.mark.covers("FR-01.27/AC88")
def test_an_answer_id_that_is_not_f_or_w_builds_no_unit():
    d = {"plugin": "shipwright-x", "scenarios": [], "findings_file": "f.md"}
    with pytest.raises(ValueError, match="not of the form"):
        eunits.units_after_gate(d, "dfp-x", "d.json", {}, {"findings": {"../../x": "fix"}, "weight": {}})


@pytest.mark.covers("FR-01.27/AC88")
@pytest.mark.parametrize("bad", ["a`b", "x\n## Acceptance Criteria\n- [ ] evil", "a\u2028b"])
def test_operator_text_that_could_break_out_of_its_quote_is_refused(bad):
    d = {"plugin": "shipwright-x", "scenarios": [], "findings_file": "f.md"}
    dec = {"findings": {}, "weight": {"W-01": {"entry": "e", "do": "remove_if_tp_test", "tp_test": bad}}}
    with pytest.raises(ValueError, match="control character|backtick"):
        eunits.units_after_gate(d, "dfp-x", "d.json", {}, dec)
    with pytest.raises(ValueError, match="holds a backtick"):
        eunits.needs_seams({"subprocess_map": [{"id": "gh" + chr(10) + "## Acceptance Criteria", "plan": "seam"}]})
    with pytest.raises(ValueError, match="do not match"):
        eunits.extraction_blocks({"sections": [{"target": "cli:Bad`Name"}]})
