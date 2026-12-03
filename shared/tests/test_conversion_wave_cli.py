"""The wave command end to end and the git collector (campaign dfp-generator, G9)."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_wave as cli  # noqa: E402
from lib import conversion_decisions as cd  # noqa: E402
from lib import conversion_wave_collect as collect  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402
from lib.conversion_weight import weight_inventory  # noqa: E402
from shared.tests.conversion_tools_helpers import DEFINITION, build_repo  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC96")

CLOSED = "| F-01 | One |\n| F-02 | Two |\n\nDisposition: F-01: unit Wf-F-01\nDisposition: F-02: later\n"
OPEN = "| F-01 | One |\n| F-02 | Two |\n\nDisposition: F-01: unit Wf-F-01\n"
MEASURE = {"tests": 120, "test_seconds": 84.5, "pins_replaced": 13, "orphans_removed": 0, "prompt_lines": 400, "gates": 9}
SAVINGS = {"version": 1, "tz": MEASURE, "after_wave": {**MEASURE, "tests": 118, "test_seconds": 80, "gates": 7}, "removed": []}

T0 = ".shipwright/planning/campaigns/dfp-acme-t0"
CAMPAIGN = ".shipwright/planning/iterate/campaigns/dfp-acme"


def make_repo(tmp_path):
    build_repo(tmp_path)
    d = {**DEFINITION, "findings_file": ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"}
    (tmp_path / d["findings_file"]).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / d["findings_file"]).write_text(CLOSED, encoding="utf-8")
    weight = weight_inventory(d, open_view(tmp_path))
    rows = cd.weight_rows(weight)
    data = cd.template("acme", ["F-01", "F-02"], rows, "fp")
    data["weight"] = {r["id"]: {"entry": r["entry"], "action": "keep", "intent": "later"} for r in rows}
    data["findings"] = {"F-01": "take along", "F-02": "later"}
    data["approvals"] = dict.fromkeys(cd.APPROVALS, "yes")
    for rel, obj in {f"{T0}/weight.json": weight, f"{T0}/savings.json": SAVINGS, f"{T0}/orphans.json": {"orphans": []}, f"{CAMPAIGN}/decisions.recorded.json": data,
                     f"{CAMPAIGN}/decisions.resolved.json": {"resolved": cd.resolve(data)}, ".shipwright/loop_state.json": {"units": [{"id": "Tz", "status": "merged"}, {"id": "Wf-F-01", "status": "merged"}]},
                     "def.json": d}.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(json.dumps(obj), encoding="utf-8")
    return tmp_path


def run(repo, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli.main([*args, "--definition", str(repo / "def.json"), "--repo-root", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def test_the_closure_and_final_commands_end_to_end(tmp_path):
    repo = make_repo(tmp_path)
    rc, out, _ = run(repo, "closure")
    assert rc == 0 and json.loads(out)["ok"] is True
    rc, out, err = run(repo, "final")
    assert rc == 0 and "What was built" in out and "# Final report: conversion of acme" in out and "Nothing. There are no orphans" in out
    (repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md").write_text(OPEN, encoding="utf-8")
    rc, out, _ = run(repo, "closure")
    assert rc == 1 and json.loads(out)["open_findings"] == ["F-02"]
    rc, out, _ = run(repo, "final", "--out", str(repo / "report.md"))
    assert rc == 1 and "finding F-02 has no answer line" in (repo / "report.md").read_text(encoding="utf-8")
    (repo / CAMPAIGN / "decisions.recorded.json").unlink()
    got = run(repo, "closure")
    assert got[0] == 2


def test_the_check_command_reads_a_change_file_and_exits_by_the_verdict(tmp_path):
    repo = make_repo(tmp_path)
    chg = repo / "change.json"
    chg.write_text(json.dumps({"unit": "Wf-F-01", "ac_items": [{"kind": "change", "ac": "x"}]}), encoding="utf-8")
    rc, out, err = run(repo, "check", "--unit", "Wf-F-01", "--change", str(chg))
    assert rc == 0 and json.loads(out)["ok"] is True and json.loads(out)["attested"] is False, err   # facts the caller wrote prove nothing about the repository
    chg.write_text(json.dumps({"unit": "Wf-F-01", "ac_items": [], "moves": [{"scenario": "s", "field": "f"}]}), encoding="utf-8")
    rc, out, _ = run(repo, "check", "--unit", "Wf-F-01", "--change", str(chg))
    assert rc == 1 and len(json.loads(out)["refusals"]) == 2
    (repo / ".shipwright/loop_state.json").write_text(json.dumps({"units": [{"id": "Tz", "status": "running"}]}), encoding="utf-8")
    got = run(repo, "check", "--unit", "Wf-F-01", "--change", str(chg))
    assert "Tz is not" in got[1]


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True, stdin=subprocess.DEVNULL)


def commit(root, message="change"):
    """Commit everything in a scratch repository and return the new HEAD (the collector reads commits, never the working tree)."""
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)
    return collect.head_commit(root)


def test_the_collector_reads_moves_deltas_removals_bloat_and_lines_from_git(tmp_path):
    g = "plugins/acme/tests/golden"
    files = {f"{g}/golden.lock.json": {"version": 1, "files": {f"{g}/S1.trace.json": "aaa", "shared/testkit/golden_trace.py": "bbb"}},
             f"{g}/promise.lock.json": {"version": 1, "promises": {f"{g}/test_promise_a.py::test_x": {"fp": "1"}}},
             f"{g}/approved_deltas.json": [], "shipwright_bloat_baseline.json": {"entries": [{"path": "old.py", "limit": 300, "current": 320}]}}
    for rel, obj in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(json.dumps(obj), encoding="utf-8")
    for rel in (f"{g}/S1.trace.json", "shared/testkit/golden_trace.py", "old.py", "docs/hooks-and-pipeline.md"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x\n", encoding="utf-8")
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, "base")
    (tmp_path / f"{g}/S1.trace.json").write_text("changed\n", encoding="utf-8")
    (tmp_path / "old.py").unlink()
    (tmp_path / "docs/hooks-and-pipeline.md").write_text("edited\n", encoding="utf-8")
    (tmp_path / "new.py").write_text("a = 1\n" * 301, encoding="utf-8")
    (tmp_path / f"{g}/approved_deltas.json").write_text(json.dumps([{"scenario": f"{g}/S1.trace.json", "field": "sha256", "cites": ["F-01"]}]), encoding="utf-8")
    (tmp_path / f"{g}/promise.lock.json").write_text(json.dumps({"version": 1, "promises": {f"{g}/test_promise_a.py::test_x": {"fp": "2"}}}), encoding="utf-8")
    (tmp_path / "shipwright_bloat_baseline.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    rem = tmp_path / "rem.json"
    rem.write_text(json.dumps([{"row": "W-01", "promise_test": "t::t"}]), encoding="utf-8")
    head = commit(tmp_path)
    c = collect.collect(tmp_path, base, head, "Ww-W-01", g, removals_file=str(rem))
    after = hashlib.sha256(b"changed\n").hexdigest()
    assert {"scenario": f"{g}/S1.trace.json", "field": "sha256", "before": "aaa", "after": after} in c["moves"] and {"scenario": f"{g}/test_promise_a.py::test_x", "field": None} in c["moves"]
    assert len(c["moves"]) == 2   # the unfrozen files that changed are not moves
    assert c["deltas"][0]["cites"] == ["F-01"] and c["docs_updated"] is True
    assert c["removals"] == [{"row": "W-01", "promise_test": "t::t", "files": ["old.py"]}]
    assert c["bloat"]["before"][0]["path"] == "old.py" and c["bloat"]["after"] == [] and c["file_lines"] == {"new.py": 301}
    rec = tmp_path / ".shipwright/planning/iterate/r1/ac-record.jsonl"
    rec.parent.mkdir(parents=True)
    rec.write_text(json.dumps({"seq": 1, "items": [{"kind": "change", "ac": "x"}]}) + "\n", encoding="utf-8")
    head = commit(tmp_path)
    got = collect.collect(tmp_path, base, head, "Ww-W-01", g, run_id="r1")
    assert got["ac_items"] == [{"kind": "change", "ac": "x"}]   # the record is part of this diff
    got = collect.collect(tmp_path, base, head, "Ww-W-01", g, run_id="r2")
    assert got["ac_items"] == []   # another run's record is not
    got = collect.collect(tmp_path, base, head, "Ww-W-01", g)
    assert got["removals"] == [{"row": None, "files": ["old.py"]}]   # a deletion nobody attached to a row


def test_the_stop_command_fills_scope_and_approved_ids_from_the_definition_and_the_record(tmp_path):
    repo = make_repo(tmp_path)
    obs = repo / "obs.json"
    obs.write_text(json.dumps({**{k: [] for k in ("replay_vs_model", "trace_moves", "approved_deltas", "units", "p17a", "listed_exempt")}, "ac_records": [{"unit": "T2", "ac": "FR-09.02.AC01", "kind": "unchanged"}],
                               "unit": "Wf-F-01", "lock_trips": [{"path": "plugins/acme/tests/golden/promise.lock.json", "cites": ["F-01"]}, {"path": "plugins/acme/tests/golden/golden.lock.json", "cites": ["F-02"]}]}), encoding="utf-8")
    rc, out, _ = run(repo, "stop", "--observation", str(obs))
    found = [(s["condition"], s["detail"]) for s in json.loads(out)["stops"]]
    assert rc == 1 and [c for c, _ in found] == ["ac_outside_scope", "promise_lock_trip"] and "golden.lock.json" in found[1][1]   # F-02 was answered later: not approved


def test_the_check_command_reads_git_and_the_baseline_at_the_base_commit(tmp_path):
    repo = make_repo(tmp_path)
    git(repo, "init", "-q")
    commit(repo, "base")
    rc, out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", "HEAD")
    assert rc == 1, err   # nothing changed since the base: no ac-at-start item, and nothing else is wrong
    assert json.loads(out)["refusals"] == ["no ac-at-start `change` or `remove` item in the diff (P21: the item authorizes the lock change)"]
    assert json.loads(out)["inputs"]["change"] == "git" and "attested" not in json.loads(out)
    # the unit edits T0's weight list (to disguise its gate): refused, and the answer is read from the branch point anyway
    w = repo / T0 / "weight.json"
    data = json.loads(w.read_text(encoding="utf-8"))
    data["entries"][0]["kind"] = "other"
    w.write_text(json.dumps(data), encoding="utf-8")
    base = collect.head_commit(repo)
    commit(repo, "disguise")
    rc, out, _ = run(repo, "check", "--unit", "Wf-F-01", "--base", base)
    assert any("never edits T0's own result" in r for r in json.loads(out)["refusals"])
    got = collect.head_commit(repo)
    assert json.loads(out)["inputs"]["head"] == got and json.loads(out)["inputs"]["required_check"] == "every ci.yml job"
    rc, _out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", "no-such-ref")   # an unresolvable base never falls back to the current tree
    assert rc == 2 and "cannot resolve the branch point" in err


def test_the_stop_command_refuses_an_observation_that_overrides_the_definition(tmp_path):
    repo = make_repo(tmp_path)
    base = {k: [] for k in ("replay_vs_model", "trace_moves", "approved_deltas", "units", "p17a", "listed_exempt", "ac_records", "lock_trips")} | {"unit": "T2"}
    obs = repo / "obs.json"
    obs.write_text(json.dumps({**base, "approved_ids": ["F-02", "F-01"]}), encoding="utf-8")
    rc, _out, err = run(repo, "stop", "--observation", str(obs))
    assert rc == 2 and "approved_ids differ" in err
    obs.write_text(json.dumps({**base, "scope_frs": ["FR-99.01"]}), encoding="utf-8")
    got = run(repo, "stop", "--observation", str(obs))
    assert got[0] == 2
    obs.write_text(json.dumps({**base, "scope_frs": ["FR-09.01"], "approved_ids": ["F-01"]}), encoding="utf-8")   # repeating the truth is fine
    got = run(repo, "stop", "--observation", str(obs))
    assert got[0] == 0


def test_the_collector_finds_the_bloat_baseline_in_its_new_place_at_base_and_now(tmp_path):
    new = ".shipwright/config/shipwright_bloat_baseline.json"
    (tmp_path / new).parent.mkdir(parents=True)
    (tmp_path / new).write_text(json.dumps({"entries": [{"path": "old.py", "limit": 300, "current": 320}]}), encoding="utf-8")
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, "base")
    (tmp_path / new).write_text(json.dumps({"entries": []}), encoding="utf-8")
    c = collect.collect(tmp_path, base, commit(tmp_path), "Ww-W-01", "plugins/acme/tests/golden")
    assert c["bloat"]["before"][0]["path"] == "old.py" and c["bloat"]["after"] == []


def test_the_collector_sees_added_deltas_a_gate_edited_out_of_its_file_and_lock_and_required_changes(tmp_path):
    build_repo(tmp_path)
    g = "plugins/acme/tests/golden"
    old_delta = {"scenario": "x", "field": "f", "before": "1", "after": "2", "approver": "op", "date": "d"}
    base_files = {f"{g}/golden.lock.json": {"files": {f"{g}/a.trace.json": "aaa", f"{g}/b.trace.json": "bbb"}, "version": 1},
                  f"{g}/promise.lock.json": {"promises": {}, "version": 1}, f"{g}/approved_deltas.json": [old_delta],
                  f"{g}/test_trace_freeze.py": 'HARNESS = "h.py"\nREQUIRED = (HARNESS, "r1.py")\n'}
    for rel, obj in base_files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding="utf-8")
    (tmp_path / "f.md").write_text("| F-01 | One |\nDisposition: F-01: later\n", encoding="utf-8")   # the findings file the definition names
    git(tmp_path, "init", "-q")
    sha = commit(tmp_path, "base")
    new_delta = {"scenario": "y", "field": "g", "cites": ["F-01"]}
    (tmp_path / f"{g}/approved_deltas.json").write_text(json.dumps([old_delta, new_delta]), encoding="utf-8")
    lock = json.loads((tmp_path / f"{g}/golden.lock.json").read_text(encoding="utf-8"))
    del lock["files"][f"{g}/b.trace.json"]   # an entry un-frozen inside the lock, no frozen file touched
    (tmp_path / f"{g}/golden.lock.json").write_text(json.dumps(lock), encoding="utf-8")
    (tmp_path / f"{g}/test_trace_freeze.py").write_text('HARNESS = "h.py"\nREQUIRED = (HARNESS,)\n', encoding="utf-8")   # r1.py dropped from REQUIRED
    ci = (tmp_path / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    (tmp_path / ".github/workflows/ci.yml").write_text(ci.replace("  acme-tests:\n    runs-on: x\n    steps:\n      - run: pytest plugins/acme\n", ""), encoding="utf-8")
    d = {**DEFINITION, "findings_file": "f.md"}
    head = commit(tmp_path)
    c = collect.collect(tmp_path, sha, head, "Ww-W-01", g, definition=d, base_view=open_view(tmp_path, sha), now_view=open_view(tmp_path, head))
    assert c["deltas"] == [new_delta] and c["deltas_dropped"] == []   # only what the unit added: the earlier entry is not its own
    assert c["gone"] == ["ci_job:.github/workflows/ci.yml:acme-tests"]
    scen = {m["scenario"] for m in c["moves"]}
    assert f"{g}/b.trace.json" in scen and "REQUIRED:r1.py" in scen
    (tmp_path / f"{g}/approved_deltas.json").write_text(json.dumps([new_delta]), encoding="utf-8")   # the earlier approval is gone
    got = collect.collect(tmp_path, sha, commit(tmp_path), "Ww-W-01", g)
    assert got["deltas_dropped"] == [old_delta]


def test_the_stop_command_needs_the_definition_prints_the_stops_and_exits_one(tmp_path):
    repo = make_repo(tmp_path)
    base = {k: [] for k in ("replay_vs_model", "trace_moves", "approved_deltas", "units", "p17a", "listed_exempt", "ac_records", "lock_trips")} | {"unit": "T2"}
    obs = repo / "obs.json"
    obs.write_text(json.dumps({**base, "p17a": [{"item": "x", "class": "unclear"}]}), encoding="utf-8")
    rc, out, _ = run(repo, "stop", "--observation", str(obs))
    assert rc == 1 and json.loads(out)["stops"][0]["condition"] == "p17a_unclear"
    obs.write_text(json.dumps(base), encoding="utf-8")
    got = run(repo, "stop", "--observation", str(obs))
    assert got[0] == 0
    obs.write_text('{"nope": 1}', encoding="utf-8")   # an unknown or missing fact is refused, never read as nothing to stop
    rc, _out, err = run(repo, "stop", "--observation", str(obs))
    assert rc == 2 and "nope" in err
    with contextlib.redirect_stderr(io.StringIO()) as err, pytest.raises(SystemExit):   # without --definition the observation would approve itself: refused
        cli.main(["stop", "--observation", str(obs)])
    assert "--definition" in err.getvalue()


def test_one_answers_file_edited_alone_is_refused_by_every_command(tmp_path):
    repo = make_repo(tmp_path)
    resolved = repo / CAMPAIGN / "decisions.resolved.json"
    data = json.loads(resolved.read_text(encoding="utf-8"))
    data["resolved"]["findings"]["F-02"] = "fix"   # the operator said later
    resolved.write_text(json.dumps(data), encoding="utf-8")
    for cmd in (("final",), ("check", "--unit", "Wf-F-02", "--change", str(repo / "c.json")), ("stop", "--observation", str(repo / "c.json"))):
        (repo / "c.json").write_text("{}", encoding="utf-8")
        rc, _out, err = run(repo, *cmd)
        assert rc == 2 and "edited alone" in err
    (repo / CAMPAIGN / "decisions.recorded.json").unlink()   # the recorded copy deleted: nothing to compare, so the resolved copy is not trusted either
    rc, _out, err = run(repo, "stop", "--observation", str(repo / "c.json"))
    assert rc == 2 and "without decisions.recorded.json" in err
