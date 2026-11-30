"""The CI warm-up of the changelog release scenarios (iterate-2026-11-29-ci-parallel-groups, trg-15f0cc94).

It must warm uv in the scenarios' own filtered environment (never the parent's, never offline), with the shape
of every step that resolves something: the audit's --with pyyaml env and the compliance project env.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "testkit"))
import warm_release_scenarios as warm  # noqa: E402


@pytest.mark.covers("FR-01.17/AC08")
def test_every_probe_runs_online_in_the_scenario_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / "parent-venv"))
    monkeypatch.setenv("UV_OFFLINE", "1")
    seen = []

    def run(cmd, **kw):
        seen.append((cmd, kw["env"], kw["cwd"]))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    assert warm.warm(tmp_path, run=run) is None
    assert [c for c, _, _ in seen] == [list(p) for p in warm.PROBES]
    assert all("UV_OFFLINE" not in env and "VIRTUAL_ENV" not in env and cwd == str(tmp_path) for _, env, cwd in seen)
    shapes = [" ".join(c) for c in warm.PROBES]
    assert any("--with pyyaml" in c and c.endswith("audit_compliance_lifecycle.py --help") for c in shapes)
    assert any("--project" in c and c.replace("\\", "/").count("plugins/shipwright-compliance") for c in shapes)


@pytest.mark.covers("FR-01.17/AC08")
def test_the_first_failing_probe_is_named_and_stops_the_warm_up(tmp_path):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 2, "", "No solution found")

    problem = warm.warm(tmp_path, run=run)
    assert len(calls) == 1 and "exit 2" in problem and "No solution found" in problem

    def boom(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 600)

    assert "timed out" in warm.warm(tmp_path, run=boom)


@pytest.mark.covers("FR-01.17/AC08")
def test_main_reports_ok_or_the_problem(monkeypatch, capsys):
    monkeypatch.setattr(warm, "warm", lambda tmp: None)
    assert warm.main() == 0 and "ok" in capsys.readouterr().out
    monkeypatch.setattr(warm, "warm", lambda tmp: "uv run --with pyyaml: exit 1")
    assert warm.main() == 1 and "exit 1" in capsys.readouterr().out
