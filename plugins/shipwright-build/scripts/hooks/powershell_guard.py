"""Read a PowerShell command for validate_command.sh.

Reads the hook payload from stdin (``tool_input.command``, and ``cwd`` for
relative delete targets) and prints the command's POSIX rewrite (shared
``lib/powershell_command``), which the checks then judge. Exits BLOCK_EXIT
(3) when it recursively deletes a drive, the filesystem root, the home folder
or a folder containing the home folder; UNDECIDED_EXIT (4) when it cannot
decide (the caller then runs its coarse check).

Known limits (a denylist over shell text, not a sandbox): paths held in other
variables or built by an expression, a pipeline into Remove-Item, .NET delete
calls, ``cmd /c``, ``Start-Process`` and ``pwsh -Command`` are not seen.

No syntax newer than Python 3.6: the hook may run it with an old system
interpreter.
"""
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS_DIR))

import shell_commands  # noqa: E402

BLOCK_EXIT = 3
UNDECIDED_EXIT = 4

REMOVERS = {"remove-item", "rm", "ri", "del", "erase", "rd", "rmdir"}
FILTERS = {"include", "exclude", "filter"}
HOME_NAMES = {"~", "$home", "${home}", "$env:userprofile", "${env:userprofile}",
              "$env:homedrive$env:homepath", "$env:homedrive", "$env:systemdrive",
              "${env:systemdrive}"}


def _to_posix():
    """shared/scripts/lib/powershell_command, loaded by file (repo and cache layout)."""
    source = HOOKS_DIR.parents[3] / "shared" / "scripts" / "lib" / "powershell_command.py"
    spec = importlib.util.spec_from_file_location("powershell_command", str(source))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.to_posix


def _normal(path):
    return re.sub(r"/+", "/", path.replace("\\", "/")).lower()


def _homes():
    found = (os.path.expanduser("~"), os.environ.get("USERPROFILE", ""))
    return {_normal(h).rstrip("/") for h in found if h.strip("~/\\")}


def protected(target, cwd=None):
    """True for a root, a home folder, or a folder that contains one.

    A relative target is read from ``cwd`` (a ``cd`` earlier in the same command
    is not followed).
    """
    path = _normal(target)
    if not path:
        return False
    if cwd and not re.match(r"^([/~$]|[a-z]:)", path):
        path = _normal(cwd).rstrip("/") + "/" + path
    parts = []
    for part in path.split("/"):
        if part == "..":
            if len(parts) == 1 and parts[0].startswith("$") and parts[0] not in HOME_NAMES:
                return False  # above an unknown variable: a documented limit
            if len(parts) <= 1:  # climbs to or above the anchor
                return True
            parts.pop()
        elif part != ".":
            parts.append(part)
    while parts and parts[-1] in ("", "*", "*.*"):
        parts.pop()
    joined = "/".join(parts)
    if not joined:
        return path.startswith("/")  # `/` and `\`, not a bare `*`
    if joined in HOME_NAMES or re.match(r"^[a-z]:$", joined):
        return True
    return any(home == joined or home.startswith(joined + "/") for home in _homes())


def _deletes_protected(words, cwd):
    if len(words) > 2 and words[1] == "=":  # $null = Remove-Item ...
        words = words[2:]
    if words[0].replace("\\", "/").rsplit("/", 1)[-1].lower() not in REMOVERS:
        return False
    recurse, targets, skip = False, [], False
    for word in words[1:]:
        if word.startswith("-"):
            name, _, value = word[1:].lower().partition(":")
            if name and "recurse".startswith(name):
                recurse = value != "$false"
            elif name in FILTERS:
                skip = not value
            elif value:
                targets.append(word.partition(":")[2])
        elif skip:  # the pattern of -Include/-Exclude/-Filter, not a target
            skip = False
        else:
            targets.append(word)
    return recurse and any(protected(part, cwd) for t in targets for part in t.split(","))


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        cwd = payload.get("cwd") or os.getcwd()  # the shell's folder, not the hook's
        rewritten = _to_posix()(payload["tool_input"]["command"])
        sys.stdout.buffer.write(rewritten.encode("utf-8", "replace"))
        for simple in shell_commands.split(rewritten):
            if simple.words and _deletes_protected(simple.words, cwd):
                return BLOCK_EXIT
    except Exception:  # shell_commands.Unparsable included
        return UNDECIDED_EXIT
    return 0


if __name__ == "__main__":
    sys.exit(main())
