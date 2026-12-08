"""Integration coverage (cross_component): registered shell hooks compose with both shell tools.

Reads every plugin's ``hooks.json`` and checks two things together: a matcher
that names ``Bash`` also names ``PowerShell`` (or the hook is a listed
exception), and the matcher's tools reach a script that judges a PowerShell
payload, through the shared rewrite two plugins load by file path.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from conftest import REPO_ROOT

PLUGINS = REPO_ROOT / "plugins"
# hook script -> why it stays on Bash alone
BASH_ONLY = {
    "bare_python_stdin_guard.py": "guards a heredoc/stdin hang; the PowerShell tool's stdin is the null device",
}


def _shell_registrations():
    for config in sorted(PLUGINS.glob("*/hooks/hooks.json")):
        for event, entries in json.loads(config.read_text(encoding="utf-8"))["hooks"].items():
            if event not in ("PreToolUse", "PostToolUse"):
                continue
            for entry in entries:
                tools = entry.get("matcher", "").split("|")
                if "Bash" in tools:
                    for hook in entry["hooks"]:
                        yield config.parents[1].name, tools, hook["command"]


@pytest.mark.covers("FR-01.05/AC14", "FR-01.10/AC28")
def test_every_shell_hook_also_matches_powershell():
    seen = list(_shell_registrations())
    for script in ("validate_command.sh", "check_rtm_coverage.py", "check_security_scan.py",
                   "mark_implementation_span.py", *BASH_ONLY):
        assert any(script in command for _, _, command in seen), f"{script} is not registered"
    missing = [(plugin, command) for plugin, tools, command in seen
               if "PowerShell" not in tools and not any(name in command for name in BASH_ONLY)]
    assert not missing, missing


@pytest.mark.covers("FR-01.05/AC15")
def test_installed_layout_resolves_the_shared_rewrite():
    """``plugins/<name>/scripts/hooks`` sits three parents below the shared tree, as in the cache."""
    guard = PLUGINS / "shipwright-build" / "scripts" / "hooks" / "powershell_guard.py"
    payload = json.dumps({"tool_input": {"command": "Remove-Item -Recurse C:\\"}})
    done = subprocess.run([sys.executable, str(guard)], input=payload.encode("utf-8"),
                          capture_output=True, timeout=30)
    assert done.returncode == 3, done.stderr
