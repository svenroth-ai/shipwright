"""F0 follow-ups to the diff-driven selection (iterate-2026-11-30-f0-followups).

* the CPU lease is sized to the SELECTED units, requested after the selection
  (trg-399c2478);
* units holding tests of the run's frozen acceptance criteria always run, and a failing
  diff-coverage gate names the skipped units (trg-7fc66a2e);
* F0's own switches never reach a unit's test process (trg-0f36bed0).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.run_test_suite as run_mod  # noqa: E402
import scripts.tools.suite_host_resources as host_mod  # noqa: E402
from scripts.tools import suite_selection_ac as ac_mod  # noqa: E402
from scripts.tools.suite_process import ProcessResult  # noqa: E402
from scripts.tools.suite_resume import ENV_OFF as RESUME_OFF  # noqa: E402
from scripts.tools.suite_selection import ENV_FULL, Selection  # noqa: E402
from scripts.tools.suite_units import SuiteConfig, Unit  # noqa: E402

_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
SHARED = ["shared/tests", "shared/scripts/tests", "shared/scripts/tools/tests", "integration-tests"]
TAG = '@pytest.mark.covers("FR-09.01/AC02")\ndef test_x():\n    pass\n'


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(root), env=_ENV, capture_output=True, text=True,
                   check=True)


def _repo(tmp_path: Path) -> Path:
    """Two plugins; beta's tests prove FR-09.01/AC02."""
    root = tmp_path / "proj"
    for name in ("shipwright-alpha", "shipwright-beta"):
        plugin = root / "plugins" / name
        (plugin / "tests").mkdir(parents=True)
        (plugin / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        (plugin / "scripts").mkdir()
        (plugin / "scripts" / f"{name[11:]}_mod.py").write_text("X = 1\n", encoding="utf-8")
    (root / "plugins" / "shipwright-beta" / "tests" / "test_beta.py").write_text(TAG)
    for d in SHARED:
        (root / d).mkdir(parents=True)
        (root / d / "keep.txt").write_text("x\n", encoding="utf-8")
    (root / ".gitignore").write_text(".shipwright/runs/\n.cov-data/\n", encoding="utf-8")
    (root / "shipwright_test_config.json").write_text(json.dumps({"suite": {"selection": {
        "run_all_paths": ["pyproject.toml"], "plugin_dependents": ["integration-tests"],
        "shared_units": SHARED, "unclaimed_units": SHARED,
        "inert_paths": [".shipwright/planning/iterate/**"]}}}), encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    (root / "plugins" / "shipwright-alpha" / "scripts" / "alpha_mod.py").write_text("X = 2\n")
    return root


def _record(root: Path, run_id: str, *acs: str) -> None:
    path = root / ".shipwright" / "planning" / "iterate" / run_id / "ac-record.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json\n" + json.dumps({"kind": "frozen", "items": [
        {"ac": ac, "kind": "change"} for ac in acs]}) + "\n", encoding="utf-8")


def _select(root: Path, run_id: str | None):
    config = run_mod.resolve_suite_config(root)
    return config, run_mod._selection.select_units(root, config, run_id=run_id)


@pytest.mark.covers("FR-01.31/AC63")
def test_units_holding_tests_of_the_runs_criteria_run_whatever_the_diff_reaches(
        tmp_path, monkeypatch):
    monkeypatch.delenv(ENV_FULL, raising=False)
    root = _repo(tmp_path)
    _, (_, units, _, selection) = _select(root, "it-ac")  # no record: the diff decides
    assert "shipwright-beta" in selection.skipped
    for form in ("FR-09.01.AC02", "FR-09.01/AC02"):  # the frozen id and the tag form
        _record(root, "it-ac", form)
        _, (_, units, _, selection) = _select(root, "it-ac")
        assert "shipwright-beta" in [u.id for u in units]
        assert "FR-09.01/AC02" in selection.selected["shipwright-beta"]
    _record(root, "it-ac", "FR-09.01.AC03")  # a criterion no test names adds nothing
    assert "shipwright-beta" in _select(root, "it-ac")[1][3].skipped


@pytest.mark.covers("FR-01.31/AC63")
@pytest.mark.parametrize("run_id", [None, "", "../escape", "C:x", "a/b", "missing-run"])
def test_no_record_adds_nothing(tmp_path, run_id):
    assert ac_mod.record_acs(tmp_path, run_id) == set()


@pytest.mark.covers("FR-01.31/AC63")
def test_an_unreadable_record_runs_every_unit_and_only_the_current_freeze_counts(
        tmp_path, monkeypatch):
    monkeypatch.delenv(ENV_FULL, raising=False)
    root = _repo(tmp_path)
    path = root / ".shipwright" / "planning" / "iterate" / "it-bad" / "ac-record.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text("{not json\n", encoding="utf-8")
    with pytest.raises(ac_mod.AcRecordError):
        ac_mod.record_acs(root, "it-bad")
    selection = _select(root, "it-bad")[1][3]
    assert selection.full and "AcRecordError" in selection.reason  # fail open: everything
    # a superseded freeze (earlier line) no longer pulls its units in
    path.write_text("\n".join(json.dumps({"items": [{"ac": ac}]})
                              for ac in ("FR-09.01.AC02", "FR-09.01.AC03")) + "\n")
    assert ac_mod.record_acs(root, "it-bad") == {("FR-09.01", "AC03")}


@pytest.mark.covers("FR-01.31/AC63")
def test_two_tags_in_one_file_never_pair_up(tmp_path):
    """A file tagged FR-01.11/AC08 and FR-01.17/AC09 does not hold FR-01.11/AC09."""
    from scripts.tools.suite_selection_refs import RefIndex, tokens_of
    toks = tokens_of('@covers("FR-01.11/AC08")\n@covers("FR-01.17.AC09")\n', "test_x.py")
    index = RefIndex(test_files={"u": [toks]})
    _record(tmp_path, "it-p", "FR-01.11.AC09")
    assert ac_mod.ac_units(tmp_path, "it-p", index) == {}
    _record(tmp_path, "it-p", "FR-01.17.AC09")  # the dotted tag form is one tag too
    assert list(ac_mod.ac_units(tmp_path, "it-p", index)) == ["u"]


@pytest.mark.covers("FR-01.31/AC63")
def test_a_record_written_by_the_real_producer_is_read(tmp_path):
    """Boundary: the record ``lib.ac_record`` itself writes (frozen, then superseded)."""
    from scripts.lib import ac_record
    for acs in (["FR-01.11.AC58"], ["FR-01.11.AC62", "FR-01.17.AC09"]):
        ac_record.append_record(tmp_path, "it-real", {"ac_decisions": [], "resolved_items": [
            {"ac": ac, "kind": "add", "new_text": "t", "owner_fr": ac[:8]} for ac in acs]})
    assert len(ac_record.read_records(tmp_path, "it-real")) == 2
    assert ac_mod.record_acs(tmp_path, "it-real") == {("FR-01.11", "AC62"), ("FR-01.17", "AC09")}


@pytest.mark.covers("FR-01.31/AC63")
def test_without_unclaimed_units_an_inert_diff_with_a_record_still_runs_everything(
        tmp_path, monkeypatch):
    """Only widens: rule 6 never stops the empty-selection fallback (here: a full run)."""
    monkeypatch.delenv(ENV_FULL, raising=False)
    root = _repo(tmp_path)
    _git(root, "checkout", "-q", "--", ".")
    cfg = root / "shipwright_test_config.json"
    data = json.loads(cfg.read_text(encoding="utf-8"))
    del data["suite"]["selection"]["unclaimed_units"]
    cfg.write_text(json.dumps(data), encoding="utf-8")
    _git(root, "commit", "-qam", "no unclaimed units")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    _record(root, "it-inert", "FR-09.01.AC02")
    assert _select(root, "it-inert")[1][3].full


@pytest.mark.covers("FR-01.31/AC63")
def test_a_failed_gate_names_the_skipped_units_and_the_full_switch():
    sel = Selection(False, "selected", {"a": "why"}, {"b": "x", "c": "y"})
    (line,) = ac_mod.skip_hint(True, sel)
    assert "b, c" in line and f"{ENV_FULL}=1" in line
    assert ac_mod.skip_hint(False, sel) == []  # a passing gate needs no hint
    assert ac_mod.skip_hint(True, Selection(True, "full", {"a": "x"})) == []


@pytest.mark.covers("FR-01.31/AC63")
@pytest.mark.parametrize("gate,fp_error,hinted", [
    ("failed", None, True), ("passed", None, False), ("failed", "source changed", False)])
def test_f0_prints_the_skip_hint_only_under_a_real_coverage_failure(
        tmp_path, monkeypatch, capsys, gate, fp_error, hinted):
    """Wiring: _finish_locked itself appends the hint (not a source-drift failure)."""
    sel = Selection(False, "selected", {"a": "why"}, {"shipwright-beta": "x"})
    result = run_mod.SuiteResult([run_mod.UnitResult("a", run_mod.PASS, 0, .01)], 0, .01,
                                 selection=sel)
    code = run_mod.GATE_FAILED if gate == "failed" else run_mod.GATE_PASSED
    monkeypatch.setattr(run_mod, "_gate_green_suite",
                        lambda *_a: run_mod.GateResult(code, ["diff-coverage: x"]))
    monkeypatch.setattr(run_mod, "emit_race_followups",
                        lambda *_a, **_k: SimpleNamespace(failed={}))
    for name in ("render_run_report", "_render_resume", "render_retry_block"):
        monkeypatch.setattr(run_mod, name, lambda *_a: [])
    run_mod._finish_locked(tmp_path, "it-h", result, "sha", fp_error)
    out = capsys.readouterr().out
    assert ("shipwright-beta" in out and f"{ENV_FULL}=1" in out) is hinted


@pytest.mark.covers("FR-01.31/AC63")
def test_an_inert_only_diff_still_runs_the_unclaimed_units_when_a_record_exists(
        tmp_path, monkeypatch):
    monkeypatch.delenv(ENV_FULL, raising=False)
    root = _repo(tmp_path)
    _git(root, "checkout", "-q", "--", ".")  # drop the plugin edit: only the record changes
    _record(root, "it-inert", "FR-09.01.AC02")
    selection = _select(root, "it-inert")[1][3]
    assert set(SHARED) <= set(selection.selected)  # the fallback still runs
    assert "shipwright-beta" in selection.selected  # plus the criterion's unit


@pytest.mark.covers("FR-01.31/AC62")
def test_the_cpu_lease_is_requested_after_the_selection_at_its_width(tmp_path, monkeypatch):
    monkeypatch.delenv(ENV_FULL, raising=False)
    root = _repo(tmp_path)
    seen = []

    @contextmanager
    def lease(_root, **kw):
        seen.append(kw)
        yield host_mod.LeaseGrant(kw["weight"], kw["capacity"], "t", 0.0)
    monkeypatch.setattr(host_mod, "host_resource_lease", lease)
    monkeypatch.setattr(run_mod, "uses_block_pool", lambda: False)
    monkeypatch.setattr(run_mod, "warm_up", lambda _root: None)
    monkeypatch.setattr(run_mod, "ensure_xdist_available", lambda *_a: None)
    monkeypatch.setattr(host_mod, "hardware_cpu_budget", lambda: 22)
    monkeypatch.setattr(run_mod, "_exec", lambda unit, *a, **k: (
        0, "ok", 0.0, (a[2] / "r.xml").parent.mkdir(parents=True, exist_ok=True)
        or (a[2] / "r.xml").write_text("<testsuites/>") or True, False, False))
    with run_mod._run_host_leased_suite(root, "it-lease") as (result, _src, _err):
        ran = sorted(r.unit_id for r in result.results)
    cpu = next(kw for kw in seen if kw["resource"] == "f0-cpu")
    assert ran == ["integration-tests", "shipwright-alpha"]
    assert cpu["weight"] == 2, "two selected serial units need two CPUs, not the configured 11"


@pytest.mark.covers("FR-01.31/AC62")
def test_the_selection_width_counts_xdist_workers_and_never_exceeds_the_config(monkeypatch):
    monkeypatch.setattr(host_mod, "hardware_cpu_budget", lambda: 22)
    config = SuiteConfig(max_workers=11, xdist={"shared/tests": 8})
    assert host_mod.selection_cpu_weight(config, ["shared/tests", "a"]) == 9
    assert host_mod.selection_cpu_weight(config, [f"u{i}" for i in range(30)]) == 11
    assert host_mod.selection_cpu_weight(config, []) == 1
    monkeypatch.setenv(host_mod.F0_LEASE_HELD, "outer:3")  # nested: still capped by the parent
    with host_mod.f0_cpu_lease(Path("."), config, run_id="r", weight=9) as grant:
        assert grant.weight == 3


@pytest.mark.covers("FR-01.31/AC64")
def test_f0s_own_switches_never_reach_a_units_test_process(tmp_path, monkeypatch):
    seen = {}

    def fake_run_process(argv, *, cwd, env, log_path, timeout, cancel_event):
        seen.update(env)
        return ProcessResult(0, "", 0.0, False)
    monkeypatch.setattr(run_mod, "_run_process", fake_run_process)
    monkeypatch.setenv(ENV_FULL, "1")
    monkeypatch.setenv(RESUME_OFF, "0")
    monkeypatch.setenv("SHIPWRIGHT_F0_HOST_CHECK", "0")  # any later F0 switch too (by prefix)
    monkeypatch.setenv(host_mod.F0_LEASE_HELD, "outer:9")  # replaced by the unit's own grant
    unit = Unit("shipwright-x", "plugins/shipwright-x", "tests")
    run_mod._exec(unit, tmp_path, None, tmp_path / "u")
    assert not {ENV_FULL, RESUME_OFF, "SHIPWRIGHT_F0_HOST_CHECK"} & set(seen)
    assert seen[host_mod.F0_LEASE_HELD] == "f0-unit:1"  # the lease marker still goes down
