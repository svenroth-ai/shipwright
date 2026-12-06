"""SCN-09, a fresh machine: the installer and the setup check run for real in a throw-away HOME (intent pyramid U8c).

The scenario of ``intent.md``: "On a fresh machine you install Shipwright into Claude Code with one command, and its own setup
check says the machine is ready." This module builds the fresh machine and runs the REAL ``scripts/install.sh`` and
``scripts/verify-setup.sh`` on it:

* a **clone** of the product: the two scripts and every plugin manifest copied from the repository into a folder whose path
  has a space in it (the installer must cope: FR-01.23/AC03);
* an empty **HOME** (shell profile, ``~/.local/bin``), so the real profile, plugin cache and settings are never read or written;
* a **PATH of its own** that holds only what the scripts need (small wrappers around the system's own ``awk``, ``grep``, ...)
  plus stand-ins for the three tools that would reach outside: ``claude`` (records its arguments), ``uv`` (records ``sync`` and
  does nothing) and ``curl`` (the installer's one network call, answered with a local script that "installs" ``uv``). A tool a test
  leaves out is genuinely missing for the scripts: the wrappers are the whole machine;
* a built environment: nothing of the caller's is inherited except what a process needs to start, so no token reaches a child.

Nothing here touches the network or the real plugin cache; the ``curl`` stand-in refuses every other use. Standard library only (ADR-044).
"""

from __future__ import annotations

import os
import shutil
import sys
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

REPO = Path(__file__).resolve().parents[2]
# what the two scripts call besides shell builtins; each becomes a wrapper around the system's own tool
SYSTEM_TOOLS = ("awk", "bash", "basename", "cat", "chmod", "cp", "cut", "dirname", "grep", "head", "ls", "mkdir", "mktemp", "mv",
                "rm", "sed", "sh", "tr", "uname", "wc")
_RECORD = 'printf "%s\\n" "$*" >> "$SW_LOG_DIR/{name}.log"\n'
# the stand-in for Claude Code records one line per argument, so a test sees what the shortcut passed and whether a path stayed whole
_CLAUDE = ('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "claude 0.0.0-stub"; exit 0; fi\n'
           'for a in "$@"; do printf "ARG:%s\\n" "$a" >> "$SW_LOG_DIR/claude.log"; done\n')
# a fake uv the fake curl "installs": records its arguments like the stub of the same name
_UV_BODY = '#!/bin/sh\n' + _RECORD.format(name="uv") + 'echo "uv 0.0.0-stub"\n'
_CURL = ('#!/bin/sh\n' + _RECORD.format(name="curl") +
         'case "$*" in *astral.sh/uv/install.sh*) ;; *) echo "curl stand-in: only the uv installer URL is answered" >&2; exit 22;; esac\n'
         'cat <<\'EOS\'\nmkdir -p "$HOME/.local/bin"\ncat > "$HOME/.local/bin/uv" <<\'EOU\'\n' + _UV_BODY +
         'EOU\nchmod +x "$HOME/.local/bin/uv"\nEOS\n')


@dataclass(frozen=True)
class Machine:
    """One fresh machine: where its clone, home, tools and logs are."""
    root: Path
    clone: Path
    home: Path
    stubs: Path
    tools: Path
    logs: Path
    bash: str

    def log(self, name: str) -> list[str]:
        path = self.logs / f"{name}.log"
        return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def find_bash() -> str | None:
    """The bash the scripts run under: Git Bash's ``usr/bin/bash.exe`` on Windows (not ``bin/bash.exe``: that launcher puts the Git
    folders in front of the PATH, so the machine would not be bare; not the WSL launcher on the PATH either, it sees no Windows
    path), the ``bash`` on the PATH on Linux and macOS."""
    if os.name == "nt":
        git = shutil.which("git")
        for root in ([Path(git).resolve().parents[1]] if git else []) + [Path(r"C:\Program Files\Git")]:
            for candidate in (root / "usr" / "bin" / "bash.exe",):
                if candidate.is_file():
                    return str(candidate)
        return None
    return shutil.which("bash")


class PrerequisiteMissing(RuntimeError):
    """The host lacks something the harness needs to build the machine: named, never a silent half-machine."""


def _bash_root(bash: str, windows: bool | None = None) -> Path | None:
    """Git for Windows keeps its tools under the folder that holds ``usr/bin/bash.exe`` (``<root>/usr/bin``, ``<root>/cmd/git.exe``)."""
    p = Path(bash)
    is_windows = os.name == "nt" if windows is None else windows
    return p.parents[2] if is_windows and p.parent.name == "bin" and p.parent.parent.name == "usr" else None


def _system_tool_paths(bash: str, names: Iterable[str], windows: bool | None = None) -> dict[str, str]:
    """Where each tool is, by looking at files, not by asking a shell what its own search path happens to find: ``/usr/bin/<tool>``
    (an MSYS path, valid inside Git Bash) from Git's own folder on Windows, the absolute path from ``shutil.which`` elsewhere."""
    root, found = _bash_root(bash, windows), {}
    for name in names:
        if root is not None:
            if (root / "usr" / "bin" / f"{name}.exe").is_file():
                found[name] = f"/usr/bin/{name}"
        elif (hit := shutil.which(name)):
            found[name] = Path(hit).resolve().as_posix()
    return found


def find_git(bash: str, windows: bool | None = None) -> str:
    """The real ``git`` as a path the wrapper can ``exec`` (forward slashes on Windows). On Windows it is the one of the same Git for
    Windows install as ``bash`` and the tools (``cmd/git.exe``, then ``mingw64/bin/git.exe``, then ``bin/git.exe``), so no host PATH
    order, shim or batch file decides; elsewhere ``shutil.which``, made absolute. Absent: a named error."""
    if (root := _bash_root(bash, windows)) is not None:
        for rel in ("cmd/git.exe", "mingw64/bin/git.exe", "bin/git.exe"):
            if (root / rel).is_file():
                return (root / rel).as_posix()
    elif (hit := shutil.which("git")):
        return Path(hit).resolve().as_posix()
    where = "Git for Windows' folders next to " + bash if root is not None else "the PATH"
    raise PrerequisiteMissing(f"git is required to build the install scenario machine, but no git was found in {where}")


def _script(path: Path, body: str) -> None:
    path.write_text(body.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
    path.chmod(0o755)


def build(root: Path, *, bash: str, with_claude: bool = True, with_git: bool = True, with_uv: bool = True,
          with_python: bool = True, python: str | None = None, broken_python3: bool = False,
          windows: bool | None = None) -> Machine:
    """Build the machine under ``root``; the ``with_*`` switches leave one prerequisite out (it is then really missing)."""
    clone = root / "Shipwright Clone"  # a space on purpose
    (clone / "scripts").mkdir(parents=True)
    for name in ("install.sh", "verify-setup.sh"):
        # LF whatever the checkout did (a Windows checkout may hold CRLF, which bash reads as part of the words)
        (clone / "scripts" / name).write_bytes((REPO / "scripts" / name).read_bytes().replace(b"\r\n", b"\n"))
    for manifest in sorted((REPO / "plugins").glob("shipwright-*/.claude-plugin/plugin.json")):
        target = clone / manifest.relative_to(REPO)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(manifest, target)
    env_lib = clone / "shared" / "scripts" / "lib"
    env_lib.mkdir(parents=True)
    shutil.copyfile(REPO / "shared" / "scripts" / "lib" / "env.py", env_lib / "env.py")
    home, stubs, tools, logs = (root / n for n in ("home", "stubs", "tools", "logs"))
    for d in (home, stubs, tools, logs):
        d.mkdir()
    found = _system_tool_paths(bash, SYSTEM_TOOLS, windows)
    if (missing := [n for n in SYSTEM_TOOLS if n not in found]):
        where = f"{_bash_root(bash, windows)}/usr/bin" if _bash_root(bash, windows) is not None else "the PATH"
        raise PrerequisiteMissing("the install scenario machine needs " + ", ".join(missing) + f", which were not found in {where}")
    for name in SYSTEM_TOOLS:
        _script(tools / name, f'#!/bin/sh\nexec "{found[name]}" "$@"\n')
    if with_git:
        _script(tools / "git", f'#!/bin/sh\nexec "{find_git(bash, windows)}" "$@"\n')
    if with_claude:
        _script(stubs / "claude", _CLAUDE)
    if with_uv:
        _script(stubs / "uv", _UV_BODY)
    if with_python:
        interpreter = Path(python or sys.executable).as_posix()
        real = f'#!/bin/sh\nexec "{interpreter}" "$@"\n'
        if broken_python3:  # the Windows placeholder: found on the PATH, exits 49 when run; the real one is called ``python``
            _script(stubs / "python3", '#!/bin/sh\necho "Python was not found; install it from the Microsoft Store" >&2\nexit 49\n')
            _script(stubs / "python", real)
        else:
            _script(stubs / "python3", real)
    _script(stubs / "curl", _CURL)
    return Machine(root, clone, home, stubs, tools, logs, bash)


def environment(m: Machine, extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """Built, never inherited: the machine's PATH and HOME, the log folder, and what a process needs to start."""
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "SystemRoot", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR") if k in os.environ}
    env.update({"HOME": str(m.home), "USERPROFILE": str(m.home), "PATH": os.pathsep.join([str(m.stubs), str(m.tools)]),
                "SW_LOG_DIR": str(m.logs), "SHELL": "/bin/bash", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"})
    env.update(extra or {})
    return env


def run_script(m: Machine, name: str, *, cwd: Path | None = None, extra_env: Mapping[str, str] | None = None
               ) -> subprocess.CompletedProcess:
    """Run ``scripts/<name>`` of the clone under the machine's own environment, with no stdin."""
    return subprocess.run([m.bash, str(m.clone / "scripts" / name)], cwd=str(cwd or m.clone), env=environment(m, extra_env),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                          stdin=subprocess.DEVNULL)
