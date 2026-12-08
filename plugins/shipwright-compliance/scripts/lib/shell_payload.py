"""The command of a shell PreToolUse payload, as the compliance gates read it.

A PowerShell command is rewritten to POSIX spellings (shared
``lib/powershell_command``), so a Windows path in ``git -C`` keeps its
backslashes and a backtick continuation stays one command. A Bash command is
returned as it came. When the rewrite cannot be loaded the raw text is used and
stderr says so: the gate still judges the command.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).resolve().parents[4] / "shared" / "scripts" / "lib" / "powershell_command.py"


def command_of(payload: dict[str, Any]) -> Any:
    command = payload.get("tool_input", {}).get("command", "")
    if payload.get("tool_name") != "PowerShell" or not isinstance(command, str):
        return command
    try:
        spec = importlib.util.spec_from_file_location("powershell_command", SOURCE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.to_posix(command)
    except Exception as exc:  # noqa: BLE001 - the gate must still judge the command
        print(f"shell_payload: PowerShell rewrite unavailable ({type(exc).__name__}); "
              "the command is read as written", file=sys.stderr)
        return command
