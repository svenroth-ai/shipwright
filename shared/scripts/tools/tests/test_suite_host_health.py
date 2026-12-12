"""F0 host-health probe (iterate-2026-11-30-f0-diff-selection, FR-01.11/AC60).

A degraded host (2026-11-29: 0.7 s per ``git --version``) made F0 time out for no test
reason. The probe warns loudly with the measured number and the advice to reboot, and
never fails or changes the run.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.suite_host_health as mod  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.31/AC60")


def _clock(step: float):
    """Each runner call advances a fake clock by ``step`` seconds."""
    now = [0.0]

    def clock():
        return now[0]

    def runner(argv, **kwargs):
        now[0] += step
        return subprocess.CompletedProcess(argv, 0)
    return clock, runner


def test_a_sick_host_is_warned_about_with_the_number_and_a_reboot_hint():
    clock, runner = _clock(0.7)
    said = []
    probes = mod.check(said.append, env={}, runner=runner, clock=clock)
    assert mod.is_sick(probes)
    text = "\n".join(said)
    assert "git --version 0.700s" in text and "SLOW" in text
    assert "about 0.02s" in text  # the healthy reference, so the number means something
    assert "reboot" in text.lower() and "F0 continues" in text


def test_a_loaded_but_healthy_interpreter_start_is_not_called_sick():
    probes = [mod.Probe("git --version", 0.03), mod.Probe("python -c pass", 0.4)]
    assert not mod.is_sick(probes)
    assert mod.is_sick([mod.Probe("git --version", 0.03), mod.Probe("python -c pass", 1.5)])


def test_a_healthy_host_gets_one_ok_line():
    clock, runner = _clock(0.01)
    said = []
    mod.check(said.append, env={}, runner=runner, clock=clock)
    assert len(said) == 1 and said[0].endswith("- ok") and "0.010s" in said[0]


def test_a_probe_that_cannot_run_is_reported_never_raised():
    def runner(argv, **kwargs):
        raise OSError("no such program")
    said = []
    probes = mod.check(said.append, env={}, runner=runner)
    assert all(p.median is None for p in probes) and not mod.is_sick(probes)
    assert "not measured" in said[0]


def test_the_probe_can_be_switched_off():
    said = []
    assert mod.check(said.append, env={mod.ENV_OFF: "0"}) == []
    assert "not measured" in said[0]


def test_the_runner_calls_the_probe_before_the_suite_lock(monkeypatch, tmp_path):
    import scripts.tools.run_test_suite as run_mod
    order = []
    monkeypatch.setattr(run_mod, "_host_health", lambda say: order.append("health"))

    class _Lock:
        def __enter__(self):
            order.append("lock")
            raise run_mod.SuiteConfigError("stop here")

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(run_mod, "coverage_run_lock", lambda root: _Lock())
    monkeypatch.setattr(sys, "argv", ["run_test_suite.py", "--project-root", str(tmp_path)])
    assert run_mod.main() == 2 and order == ["health", "lock"]
