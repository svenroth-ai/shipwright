"""F0 diff-driven unit selection - wiring into the runner, the evidence and the host slots
(iterate-2026-11-30-f0-diff-selection).

A skipped unit is recorded as SKIPPED (never passed) in the result, the retained manifest
and the staged evidence; every heavy local test run takes a slot from F0's host pool and
starts its timeouts only after the grant. Rules and fallbacks: ``test_suite_selection.py``;
the real map: ``test_suite_selection_real_map.py``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.run_test_suite as run_mod  # noqa: E402
import scripts.tools.stage_f0_evidence as stage  # noqa: E402
import scripts.tools.suite_host_resources as host_mod  # noqa: E402
from scripts.tools.suite_process import ProcessResult  # noqa: E402
from scripts.tools.suite_report import render_run_report  # noqa: E402
from scripts.tools.suite_retention import SKIPPED, Retention  # noqa: E402
from scripts.tools.suite_selection import ENV_FULL  # noqa: E402
from scripts.tools.suite_units import SuiteConfig, Unit  # noqa: E402

_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
SHARED = ["shared/tests", "shared/scripts/tests", "shared/scripts/tools/tests", "integration-tests"]


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=str(root), env=_ENV, capture_output=True, text=True,
                   check=True)


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for name in ("shipwright-alpha", "shipwright-beta"):
        plugin = root / "plugins" / name
        (plugin / "tests").mkdir(parents=True)
        (plugin / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        (plugin / "scripts").mkdir()
        (plugin / "scripts" / f"{name[11:]}_mod.py").write_text("X = 1\n", encoding="utf-8")
    for d in SHARED:
        (root / d).mkdir(parents=True)
        (root / d / "keep.txt").write_text("x\n", encoding="utf-8")
    (root / ".gitignore").write_text(".shipwright/\n.cov-data/\n", encoding="utf-8")
    (root / "shipwright_test_config.json").write_text(json.dumps({"suite": {"selection": {
        "run_all_paths": ["pyproject.toml"], "plugin_dependents": ["integration-tests"],
        "shared_units": SHARED, "unclaimed_units": SHARED}}}), encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return root


def _run(root: Path, monkeypatch, run_id="it-sel"):
    ran = []

    def fake_exec(unit, project_root, xdist_workers, tmp_dir, timeout=None, cancel_event=None,
                  cache_dir=None, extra_args=()):
        ran.append(unit.id)
        tmp_dir.mkdir(parents=True, exist_ok=True)
        (tmp_dir / "r.xml").write_text("<testsuites/>", encoding="utf-8")
        return 0, "ok", 0.01, True, False, False
    monkeypatch.setattr(run_mod, "_exec", fake_exec)
    config = run_mod.resolve_suite_config(root)
    result = run_mod.run_suite(root, config, budget_total=2, preflight=False, run_id=run_id,
                               resume=False)
    return result, ran


@pytest.mark.covers("FR-01.11/AC58")
def test_a_plugin_only_change_runs_two_units_and_records_the_rest_as_skipped(tmp_path,
                                                                            monkeypatch):
    monkeypatch.delenv(ENV_FULL, raising=False)
    root = _repo(tmp_path)
    (root / "plugins" / "shipwright-alpha" / "scripts" / "alpha_mod.py").write_text("X = 2\n")
    result, ran = _run(root, monkeypatch)
    assert sorted(ran) == ["integration-tests", "shipwright-alpha"]
    assert result.exit_code == 0 and not result.selection.full
    assert set(result.selection.skipped) == {"shipwright-beta", *SHARED} - {"integration-tests"}
    report = "\n".join(render_run_report(result))
    assert "4 skipped locally, NOT passed" in report and "SKIP shipwright-beta" in report

    published = sorted((root / ".shipwright" / "runs" / "f0-evidence" / "published").iterdir())
    manifest = json.loads((published[-1] / "manifest.json").read_text(encoding="utf-8"))
    outcomes = {u["unit_id"]: u["outcome"] for u in manifest["units"]}
    assert outcomes["shipwright-beta"] == SKIPPED and outcomes["shipwright-alpha"] == "pass"
    assert manifest["unit_selection"]["skipped"].keys() == result.selection.skipped.keys()
    # staging accepts it, stages only what ran, and labels the evidence selection-local
    run_dir, reports = stage.validated_junit_reports(root, "it-sel")
    assert len(reports) == 2
    assert set(stage.published_skipped(run_dir)) == set(result.selection.skipped)


@pytest.mark.covers("FR-01.11/AC58")
def test_the_force_switch_runs_every_unit(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    (root / "plugins" / "shipwright-alpha" / "scripts" / "alpha_mod.py").write_text("X = 2\n")
    monkeypatch.setenv(ENV_FULL, "1")
    result, ran = _run(root, monkeypatch)
    assert len(ran) == 6 and result.selection.full and not result.selection.skipped


@pytest.mark.covers("FR-01.11/AC58")
def test_a_skipped_outcome_the_selection_does_not_name_is_refused(tmp_path):
    root = tmp_path / "p"
    (root / "plugins" / "shipwright-x" / "tests").mkdir(parents=True)
    (root / "plugins" / "shipwright-x" / "pyproject.toml").write_text("", encoding="utf-8")
    retention = Retention(project_root=root, run_id="r")
    retention.record_skipped(Unit("shipwright-x", "plugins/shipwright-x", "tests"), "why")
    retention.publish()  # no unit_selection block: the skip is unaccounted for
    with pytest.raises(stage.StageError, match="unit_selection disagree"):
        stage.validated_junit_reports(root, "r")


# --------------------------------------------------------------------------- host slots + timeouts
@pytest.mark.covers("FR-01.11/AC59")
def test_heavy_runs_draw_on_the_f0_pool_and_ci_is_a_no_op(monkeypatch, tmp_path):
    seen = []

    @contextmanager
    def lease(root, **kw):
        seen.append(kw)
        yield host_mod.LeaseGrant(kw["weight"], kw["capacity"], "t", 0.0)
    monkeypatch.setattr(host_mod, "host_resource_lease", lease)
    with host_mod.heavy_test_slot(tmp_path, purpose="events-replay", weight=2, env={}) as g:
        assert g.weight == 2
    assert seen[0]["resource"] == "f0-cpu" and "events-replay" in seen[0]["owner"]
    with host_mod.heavy_test_slot(tmp_path, purpose="x", env={"CI": "true"}) as g:
        assert g.ticket == "ci"
    assert len(seen) == 1
    # inside an F0 unit the parent F0 holds the pool: never queue on it again (deadlock)
    with host_mod.heavy_test_slot(tmp_path, purpose="x", weight=8,
                                  env={host_mod.F0_LEASE_HELD: "f0-unit:3"}) as g:
        assert g.ticket == "inside-f0" and g.weight == 3  # never more than the parent holds
    assert len(seen) == 1
    # a heavy runner nested in another one (a snapshot whose test command runs F0) rides
    # on the outer slot instead of queueing behind it forever
    monkeypatch.delenv(host_mod.F0_LEASE_HELD, raising=False)
    monkeypatch.delenv("CI", raising=False)  # the nested path is the local one (CI is a no-op)
    with host_mod.heavy_test_slot(tmp_path, purpose="outer", weight=2):
        with host_mod.heavy_test_slot(tmp_path, purpose="inner", weight=6) as inner:
            assert inner.ticket == "inside-f0" and inner.weight == 2
    assert len(seen) == 2 and host_mod.F0_LEASE_HELD not in os.environ


@pytest.mark.covers("FR-01.11/AC59")
def test_f0_started_under_a_held_slot_never_queues_on_it(monkeypatch, tmp_path):
    """behavior_snapshot / an F0 unit runs F0: on a small host F0 asks for the WHOLE pool
    while its parent holds part of it - it must ride on the held slot, not wait forever."""
    def lease(*_a, **_k):
        raise AssertionError("must not queue on the pool its parent holds")
    monkeypatch.setattr(host_mod, "host_resource_lease", lease)
    monkeypatch.setenv(host_mod.F0_LEASE_HELD, "behavior-snapshot:1")
    with host_mod.f0_cpu_lease(tmp_path, SuiteConfig(max_workers=4), run_id="r") as grant:
        assert grant.ticket == "inside-held-slot" and grant.weight == 1  # capped to the parent


@pytest.mark.covers("FR-01.11/AC59")
def test_a_slot_that_cannot_be_coordinated_warns_and_runs(monkeypatch, tmp_path, capsys):
    @contextmanager
    def lease(root, **kw):
        raise host_mod.HostLeaseError("not a git checkout")
        yield
    monkeypatch.setattr(host_mod, "host_resource_lease", lease)
    monkeypatch.setattr(host_mod, "uses_block_pool", lambda: False)
    with host_mod.heavy_test_slot(tmp_path, purpose="behavior-snapshot", env={}) as g:
        assert g.ticket == "unleased"
        assert host_mod.F0_LEASE_HELD not in os.environ  # nothing held: nested runners queue
    assert "WITHOUT a host slot" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11/AC59")
@pytest.mark.parametrize("path,first_test_call", [
    ("shared/scripts/tools/events_replay_gate.py", "results = map_attempts("),
    ("scripts/run_full_suite_evidence.py", "results = [run_root("),
    ("shared/scripts/tools/behavior_snapshot.py", "_cmd_snapshot(args) if"),
])
def test_every_heavy_local_runner_takes_the_slot_before_its_tests(path, first_test_call):
    """The slot is entered BEFORE the first test process starts, so its timeouts (which
    start at process start) never include the wait for the slot."""
    source = (Path(__file__).resolve().parents[4] / path).read_text(encoding="utf-8")
    assert source.index("with heavy_test_batch(") < source.index(first_test_call), path


@pytest.mark.covers("FR-01.11/AC59")
def test_a_unit_timeout_starts_after_its_budget_slot_is_granted(tmp_path, monkeypatch):
    """The per-unit timeout is handed to the process runner in full, and only once the
    unit holds its slot: time spent queueing never counts against it."""
    root = tmp_path / "proj"
    for name in ("shipwright-a", "shipwright-b"):
        (root / "plugins" / name / "tests").mkdir(parents=True)
        (root / "plugins" / name / "pyproject.toml").write_text("", encoding="utf-8")
    calls = []
    lock = threading.Lock()

    def fake_run_process(argv, *, cwd, env, log_path, timeout, cancel_event):
        with lock:
            calls.append((time.monotonic(), timeout))
        time.sleep(0.3)  # holds the ONE slot; the other unit queues meanwhile
        (Path(log_path).parent / "r.xml").write_text("<testsuites/>", encoding="utf-8")
        return ProcessResult(0, "", 0.3, False)
    monkeypatch.setattr(run_mod, "_run_process", fake_run_process)
    result = run_mod.run_suite(root, SuiteConfig(timeout_seconds=5), budget_total=1,
                               preflight=False, resume=False)
    assert result.exit_code == 0
    (t1, to1), (t2, to2) = sorted(calls)
    assert to1 == to2 == 5, "the queued unit must get its whole timeout"
    assert t2 - t1 >= 0.29, "the second unit started only after the first released the slot"
