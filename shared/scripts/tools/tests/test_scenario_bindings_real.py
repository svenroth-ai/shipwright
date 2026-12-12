"""The real repository: every key scenario is bound to a test or says why not, and the marker is registered
everywhere the other markers are (intent-pyramid U8a, FR-01.11/AC104)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
TOOL = ROOT / "shared" / "scripts" / "tools" / "select_scenarios.py"

pytestmark = pytest.mark.covers("FR-01.31/AC104")

#: The scenarios the brief names for this unit (SCN-03 to SCN-08) plus the audit cross-check (SCN-10).
MUST_BE_BOUND = {"SCN-03", "SCN-04", "SCN-05", "SCN-06", "SCN-07", "SCN-08", "SCN-10"}


def _check() -> dict:
    proc = subprocess.run([sys.executable, str(TOOL), "--project-root", str(ROOT), "--check", "--json"],
                          capture_output=True, text=True, encoding="utf-8")
    assert proc.returncode in (0, 5), proc.stderr
    return json.loads(proc.stdout)


def test_marks_intent_and_config_agree_on_the_real_repository():
    out = _check()
    assert out["problems"] == [] and out["ok"]


def test_the_named_scenarios_are_bound_and_the_overnight_run_is_left_unbound_with_a_reason():
    out = _check()
    assert MUST_BE_BOUND <= set(out["bound"])
    config = json.loads((ROOT / "shared" / "config" / "scenario_selection.json").read_text(encoding="utf-8"))
    assert config["unbound"]["SCN-14"].strip()
    assert "SCN-14" not in out["bound"]


def test_every_pytest_config_that_registers_the_covers_marker_registers_the_scenario_marker():
    configs = [ROOT / "pyproject.toml", *sorted((ROOT / "plugins").glob("*/pyproject.toml"))]
    # shipwright-changelog is excluded on purpose: its pyproject.toml is frozen by the golden-trace lock
    # (plugins/shipwright-changelog/tests/golden/golden.lock.json), so it carries no scenario-bound test.
    registering = [p for p in configs if '"covers:' in p.read_text(encoding="utf-8")
                   and p.parent.name != "shipwright-changelog"]
    assert len(registering) >= 13  # the repo root and the plugins that already register it
    missing = [p.relative_to(ROOT).as_posix() for p in registering
               if not re.search(r'^\s*"scenario: ', p.read_text(encoding="utf-8"), re.M)]
    assert missing == []


def test_the_real_limits_are_the_operators_two_scenarios_and_five_minutes():
    config = json.loads((ROOT / "shared" / "config" / "scenario_selection.json").read_text(encoding="utf-8"))
    assert (config["max_scenarios"], config["budget_minutes"]) == (2, 5)
