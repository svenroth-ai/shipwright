"""The context-cost meter stays a Stop hook, and the tool-call counter it
replaced stays retired (harness audit 2026-12-08, F5). Reuses
test_phase_plugin_hooks_consistency's manifest parsing.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

# A relative import, not a sys.path insertion: shared/tests/__init__.py makes
# this package-relative and avoids putting shared/tests itself on sys.path.
# That insertion (this file's previous approach) shadowed shared/scripts/
# tools with shared/tests/tools/ (a same-named, unrelated sibling test
# package -- test_validate_deploy_profile.py's home) for every OTHER test
# file collected afterward in the same session, breaking any deferred
# ``from tools...`` import wherever collection order put this file first
# (external-review-adjacent finding surfaced while fixing
# iterate-2026-08-07-context-cost-meter's review findings).
from .test_phase_plugin_hooks_consistency import _hook_commands, _load_hooks

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.covers("FR-01.20/AC05")
def test_retired_tool_counter_is_registered_nowhere():
    for manifest in sorted(REPO_ROOT.glob("plugins/*/hooks*/hooks.json")):
        assert "track_tool_calls" not in manifest.read_text(encoding="utf-8"), manifest


@pytest.mark.covers("FR-01.20/AC05")
def test_retired_tool_counter_stub_exits_clean_and_writes_nothing(tmp_path):
    """Sessions that loaded the old build hooks.json still call it."""
    (tmp_path / "shipwright_run_config.json").write_text("{}", encoding="utf-8")
    stub = REPO_ROOT / "shared" / "scripts" / "hooks" / "track_tool_calls.py"
    proc = subprocess.run([sys.executable, str(stub)], input="{\"tool_response\": \"" + "x" * 1_000_000 + "\"}", capture_output=True,
                          text=True, cwd=tmp_path, timeout=60)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not (tmp_path / ".shipwright").exists()


@pytest.mark.covers("FR-01.20/AC05")
def test_context_cost_hook_stays_a_stop_hook():
    hooks = _load_hooks("shipwright-build")
    assert "track_context_cost.py" in _hook_commands(hooks.get("Stop") or [])
    assert "track_context_cost.py" not in _hook_commands(hooks.get("PostToolUse") or [])
