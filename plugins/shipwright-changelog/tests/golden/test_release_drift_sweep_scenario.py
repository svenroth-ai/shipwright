"""The drift sweep in a real ``release.py prepare`` on a scratch repository (intent pyramid U6c, FR-01.09/AC17).

The frozen golden scenarios run in scratch repos that hold no requirements, so the sweep there only ever answers ``skipped`` and
no trace moves. This is the one scenario where the sweep has something to route: the shipped drift fixture is committed as the
project's spec, the real CLI runs the real tool, and the working tree and the index are the same before and after.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from . import scenario_support as ss
from .driver_cli import CliDriver

pytestmark = pytest.mark.covers("FR-01.09/AC17")

_CATALOG = Path(__file__).resolve().parents[4] / "shared" / "scripts" / "tests" / "fixtures" / "ac_drift" / "shipwright_catalog.md"


def test_prepare_routes_a_drifting_requirement_as_a_notice_and_leaves_the_tree_alone(make_project):
    scratch = ss.ready_release(make_project)
    spec = scratch.repo / ".shipwright" / "planning" / "01-adopted" / "spec.md"
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text(_CATALOG.read_text(encoding="utf-8"), encoding="utf-8")
    scratch.git("add", ".shipwright/planning/01-adopted/spec.md")
    scratch.git("commit", "-q", "-m", "docs: requirements for the sweep")
    before = scratch.git("status", "--porcelain", "--ignored")
    code, out = CliDriver()._release(scratch, "prepare")
    after = scratch.git("status", "--porcelain", "--ignored")
    assert code == 0 and out["status"] == "ok", out
    assert out["drift_sweep"]["status"] == "ok" and out["drift_sweep"]["routed"] == ["FR-01.01"]
    assert any(n.startswith("Notice: drift sweep") and "FR-01.01" in n for n in out["notices"])
    assert "drift-sweep" in [c["key"] for c in out["commands"]]
    assert after == before  # the run state lives inside .git (git rev-parse --git-path), so the working tree and the ignored files are untouched
