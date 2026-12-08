"""Stop ``git reset --hard`` and ``--no-verify`` (constitution NEVER rules).

Used by validate_command.sh. Reads the command from stdin. Exits BLOCK_EXIT (3)
with one line per broken rule on stdout, 0 to allow, UNDECIDED_EXIT (4) when it
cannot decide (the caller then runs its coarse check).

Only the git subcommand's own options count: option values (a commit message),
everything after ``--``, quoted mentions and heredoc text never match. Commands
handed to ``bash -c``, ``eval``, a shell reading a heredoc or ``rebase -x`` are
inspected too.

A project switches the guard off with ``{"command_guard": {"enabled": false}}``
in its shipwright_iterate_config.json. Anything else, an unreadable file
included, leaves it on.

Known limits (a denylist over shell text, not a sandbox): git aliases,
``core.hooksPath`` or environment variables that disable hooks, calls made from
inside a script or program, a command piped into a shell, and tools other than
Bash and PowerShell are not seen (PowerShell text arrives already rewritten by
powershell_guard.py).
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS_DIR))

import force_push_guard as shared_parsing  # noqa: E402
import shell_commands  # noqa: E402

BLOCK_EXIT = 3
UNDECIDED_EXIT = 4

RESET_HARD = (
    "BLOCKED [never-reset-hard]: git reset --hard throws away uncommitted work. "
    "Use git reset --keep <ref>, which refuses instead of overwriting local changes, or ask the operator."
)
NO_VERIFY = (
    "BLOCKED [never-no-verify]: --no-verify (git commit and git am: -n) skips the git hooks. "
    "Fix what the hook reports, or tell the operator."
)

GIT_VALUE_OPTS = shared_parsing.GIT_VALUE_OPTS | {"--config-env"}
# subcommand -> (long options, short letters) that take the NEXT argument as value
VALUE_OPTS = {
    "commit": ({"--message", "--file", "--author", "--date", "--template", "--reuse-message",
                "--reedit-message", "--squash", "--fixup", "--cleanup", "--trailer",
                "--pathspec-from-file"}, "mFCct"),
    "merge": ({"--message", "--file", "--strategy", "--strategy-option", "--into-name"}, "mFsX"),
    "pull": ({"--strategy", "--strategy-option"}, "sX"),
    "push": ({"--push-option", "--repo", "--receive-pack", "--exec"}, "o"),
    "rebase": ({"--onto", "--strategy", "--strategy-option", "--exec"}, "sXx"),
    "am": (set(), ""),
    "reset": ({"--pathspec-from-file"}, ""),
}
# short letters whose value is glued to them: the rest of the cluster is not flags
ATTACHED = {"commit": "Su", "merge": "S", "pull": "S", "rebase": "SC", "am": "SCp"}
SHORT_NO_VERIFY = {"commit", "am"}  # elsewhere -n means dry-run or no-stat


def _git_call(words):
    """``(subcommand, args)`` when the simple command runs git, else None."""
    exe = shared_parsing._exe_index(words)
    if exe is None or shared_parsing._basename(words[exe]).lower() not in ("git", "git.exe"):
        return None
    i = exe + 1
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in GIT_VALUE_OPTS else 1
    return (words[i], words[i + 1:]) if i < len(words) else None


def _options(sub, args):
    """The subcommand's own options as ``(flags, exec_values)``."""
    long_values, short_values = VALUE_OPTS[sub]
    flags, execs, take = [], [], None
    for arg in args:
        if take is not None:
            if take in ("--exec", "x") and sub == "rebase":
                execs.append(arg)
            take = None
        elif arg == "--":
            break
        elif arg.startswith("--"):
            name, eq, value = arg.partition("=")
            flags.append(name)
            # `--mess` is `--message` to git too: its value is not a flag
            full = [v for v in long_values if v == name or (len(name) > 4 and v.startswith(name))]
            if len(full) == 1:
                if not eq:
                    take = full[0]
                elif full[0] == "--exec" and sub == "rebase":
                    execs.append(value)
        elif arg.startswith("-"):
            for pos, letter in enumerate(arg[1:], start=1):
                flags.append("-" + letter)
                if letter in short_values:
                    if pos == len(arg) - 1:
                        take = letter
                    elif letter == "x":
                        execs.append(arg[pos + 1:])
                    break
                if letter in ATTACHED.get(sub, ""):
                    break
    return flags, execs


def _abbreviates(flag, full, shortest):
    """git accepts any unambiguous prefix of a long option."""
    return full.startswith(flag) and len(flag) >= len(shortest)


def _judge(command, found):
    words = command.words
    exe = shared_parsing._exe_index(words)
    if exe is None:
        return
    head, rest = shared_parsing._basename(words[exe]).lower(), words[exe + 1:]
    if head == "eval":
        _inspect(" ".join(rest), found)
    elif head in shared_parsing.SHELLS:
        _judge_shell(command, rest, found)
    call = _git_call(words)
    if call is None or call[0] not in VALUE_OPTS:
        return
    sub = call[0]
    flags, execs = _options(*call)
    if sub == "reset":
        if any(_abbreviates(f, "--hard", "--ha") for f in flags):
            found.add(RESET_HARD)
        return
    if any(_abbreviates(f, "--no-verify", "--no-veri") for f in flags) or (
        sub in SHORT_NO_VERIFY and "-n" in flags
    ):
        found.add(NO_VERIFY)
    for text in execs:
        _inspect(text, found)


def _judge_shell(command, args, found):
    for prev, arg in zip(args, args[1:]):
        if prev.startswith("-") and not prev.startswith("--") and "c" in prev[1:]:
            _inspect(arg, found)
            return
    if all(a.startswith("-") for a in args):  # the shell reads its script from stdin
        for text in command.stdin:
            _inspect(text, found)


def _inspect(text, found):
    for command in shell_commands.split(text):
        _judge(command, found)


def violations(text):
    """The messages of every rule ``text`` would break, sorted."""
    found = set()
    _inspect(text, found)
    return sorted(found, reverse=True)


def _paths():
    """shared/scripts/lib/shipwright_paths, loaded by file (repo and cache layout)."""
    source = HOOKS_DIR.parents[3] / "shared" / "scripts" / "lib" / "shipwright_paths.py"
    spec = importlib.util.spec_from_file_location("shipwright_paths", source)
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("shipwright_paths", module)
    spec.loader.exec_module(module)
    return module


def switched_off(start):
    """True only when the project at or above ``start`` says ``enabled: false``."""
    try:
        paths = _paths()
        start = Path(start).resolve()
        for directory in (start, *start.parents):
            config = paths.path("iterate_config", directory)
            if config.is_file():
                data = json.loads(config.read_text(encoding="utf-8-sig"))
                return data["command_guard"]["enabled"] is False
            if (directory / ".git").exists():  # never read another project's setting
                break
    except Exception:  # unreadable, wrong shape, layout fault: the guard stays on
        return False
    return False


def main():
    project = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        found = violations(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        return 0 if switched_off(project) else UNDECIDED_EXIT
    if not found or switched_off(project):
        return 0
    print(" ".join(found))
    return BLOCK_EXIT


if __name__ == "__main__":
    sys.exit(main())
