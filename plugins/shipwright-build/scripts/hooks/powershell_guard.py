"""Read a PowerShell command for validate_command.sh.

Reads the hook payload from stdin (``tool_input.command``) and prints the
command's POSIX rewrite (shared ``lib/powershell_command``), which the checks
then judge. Exits UNDECIDED_EXIT (4) when it cannot rewrite (the caller then
runs its coarse check).

No syntax newer than Python 3.6: the hook may run it with an old system
interpreter.
"""
import importlib.util
import json
import sys
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
UNDECIDED_EXIT = 4


def _to_posix():
    """shared/scripts/lib/powershell_command, loaded by file (repo and cache layout)."""
    source = HOOKS_DIR.parents[3] / "shared" / "scripts" / "lib" / "powershell_command.py"
    spec = importlib.util.spec_from_file_location("powershell_command", str(source))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.to_posix


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        rewritten = _to_posix()(payload["tool_input"]["command"])
        sys.stdout.buffer.write(rewritten.encode("utf-8", "replace"))
    except Exception:
        return UNDECIDED_EXIT
    return 0


if __name__ == "__main__":
    sys.exit(main())
