"""MAINTAINER TOOL (not shipped): shared plumbing of f0_wsl.py - WSL calls, paths, git."""
from __future__ import annotations

import re
import shlex
import subprocess  # nosec B404 - fixed argv, shell=False
from pathlib import Path

import os

WSL_EXE = os.environ.get("F0_WSL_EXE", "wsl.exe")  # test seam: point at a missing binary to probe the preflight
# ONE block for every machine-specific path; each can be overridden by an environment variable.
ROOTDIR = os.environ.get("F0_WSL_DIR", ".shipwright-f0")  # under $HOME in WSL: mirrors, worktrees, bin, tmp, locks
NODE_BIN = os.environ.get("F0_WSL_NODE_BIN", "$HOME/.local/node22/bin")  # Node 22 for the Node repos
USER_BIN = os.environ.get("F0_WSL_USER_BIN", "$HOME/.local/bin")  # where uv lives on our WSL
if not re.fullmatch(r"[.]?[A-Za-z0-9][A-Za-z0-9._-]{0,40}", ROOTDIR):  # it is interpolated into bash and into rm -rf paths
    raise SystemExit(f"f0_wsl: F0_WSL_DIR {ROOTDIR!r} is not a plain directory name under $HOME")
for _v in (NODE_BIN, USER_BIN):  # a path that may start with $HOME, nothing else shell-active
    if not re.fullmatch(r"[A-Za-z0-9_./$-]+", _v) or "$(" in _v or ".." in _v.split("/"):
        raise SystemExit(f"f0_wsl: unsafe path override {_v!r} (letters, digits, _ . / - and a leading $HOME only)")
BASE = f'"$HOME/{ROOTDIR}"'  # always expanded by bash inside double quotes; every other part is validated
MARKERS = f"$HOME/{ROOTDIR}/markers"  # one start-marker file per run (provenance of copied evidence)
TMPROOT = f"{BASE}/tmp"  # per-run scratch lives in TMPROOT/<run>-<token>, never on tmpfs
# BIN holds only uv/uvx: a user-level bin dir that ALSO holds a gh (~/.local/bin on our WSL) is dropped from
# PATH by the release-scratch test fixture, which would hide uv from those tests.
PATHS = f'export PATH="$HOME/{ROOTDIR}/bin:{NODE_BIN}:{USER_BIN}:/usr/local/bin:/usr/bin:/bin"'
SAFE = re.compile(r"(?!helper-)[A-Za-z0-9][A-Za-z0-9._-]{0,63}")  # helper-* is reserved for the admission checkouts
UPLOAD_PACK = shlex.quote("git -c uploadpack.allowAnySHA1InWant=true upload-pack")
# ONE lock for every mirror/helper mutation, bounded so a hung fetch cannot block the others forever
LOCK = f'mkdir -p {BASE}; exec 9>"$HOME/{ROOTDIR}/mirror.lock"; flock -w 900 9 || {{ echo "mirror lock busy for 15 min"; exit 95; }}'


def wsl(script: str, *, stream: bool = False) -> subprocess.CompletedProcess:
    """Run a bash script inside the default distro (script goes in on stdin as LF bytes)."""
    argv = [WSL_EXE, "-e", "bash", "-l", "-s"]
    payload = script.replace("\r\n", "\n").encode("utf-8") + b"\n"
    if stream:
        r = subprocess.run(argv, input=payload)  # noqa: S603
        return subprocess.CompletedProcess(argv, r.returncode, "", "")
    r = subprocess.run(argv, input=payload, capture_output=True)  # noqa: S603
    return subprocess.CompletedProcess(argv, r.returncode, r.stdout.decode("utf-8", "replace"),
                                       r.stderr.decode("utf-8", "replace"))


def wpath(p: Path) -> str:
    """Windows path -> /mnt/... path, computed locally (no wslpath round trip)."""
    s = str(p.resolve()).replace("\\", "/")
    return f"/mnt/{s[0].lower()}{s[2:]}" if len(s) > 1 and s[1] == ":" else s


def git(repo: Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")  # noqa: S603
    if r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()
