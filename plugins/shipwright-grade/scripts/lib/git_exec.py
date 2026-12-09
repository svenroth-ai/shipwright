"""git_exec — the single hardened, read-only git runner for the grader.

Every git call the grader makes goes through here (untrusted-repo threat model); the compliance
collector reused for a grade from the project's own records is handed this runner for its one
``git log`` (``authoritative._hardened_git``, with the output cap below), and run on its own it
starts git itself:

- **list-arg, ``shell=False``** — never string-concatenated.
- **named repository only** — inherited ``GIT_DIR``-style variables are dropped.
- **repo-config neutralised** — ``-c`` flags disable the target repo's fsmonitor,
  pager and hooks, and set ``safe.directory=*`` so grading a repo owned by
  another user does not fail on "dubious ownership". Read-only porcelain
  (``log``/``rev-parse``/``remote``) doesn't run hooks today, but this keeps the
  hostile-input posture consistent and safe for the index-touching and clone commands it also runs.
- **bounded output** — ``max_bytes`` reads at most N bytes then terminates the
  process, so a hostile repo with multi-MB commit bodies cannot buffer GBs.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
from pathlib import Path
from typing import Callable

#: A git runner: ``(args, cwd, *, timeout) -> (returncode, stdout)``, the shape
#: of :func:`run_git`. Injected in tests in place of the network clone.
GitRunner = Callable[..., tuple[int, str]]

_HARDENING = [
    "-c", "core.fsmonitor=false",
    "-c", "core.pager=cat",
    "-c", f"core.hooksPath={os.devnull}",
    "-c", "safe.directory=*",
]


_REPOSITORY_POINTERS = frozenset({
    "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_NAMESPACE",
    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE", "GIT_REPLACE_REF_BASE",
})


#: Configuration handed down through the environment (``git -c`` of a parent).
_INJECTED_CONFIG = ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")


def _noninteractive_env() -> dict[str, str]:
    """Env that makes every git call strictly non-interactive.

    Without this, a clone of a private/404 HTTPS remote prompts
    ``Username for 'https://…':`` and an ``ssh://git@…`` remote prompts for a
    host-key/passphrase — both **block on the inherited TTY until the timeout**,
    which would violate the standalone CLI's "never blocks" contract. We disable
    the terminal prompt, neutralise the credential/askpass helpers, and force SSH
    batch mode with a short connect timeout so an unreachable remote fails fast.
    """
    return {
        # The caller names the repository: an inherited pointer (a git hook sets
        # these) must not redirect a command, least of all the checkout of a copy.
        **{k: v for k, v in os.environ.items() if k not in _REPOSITORY_POINTERS},
        # Large-file pointers stay pointers: fetching their content is another
        # network call, and a clone and a copy must hold the same bytes.
        "GIT_LFS_SKIP_SMUDGE": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "echo",
        "GCM_INTERACTIVE": "never",
        "GIT_SSH_COMMAND": (
            "ssh -oBatchMode=yes -oStrictHostKeyChecking=accept-new "
            "-oConnectTimeout=10"
        ),
    }


def run_git(
    args: list[str], cwd: Path, *, timeout: int = 30, max_bytes: int | None = None,
    own_config_only: bool = False,
) -> tuple[int, str]:
    """Run a read-only git command. Returns ``(returncode, stdout)``.

    With ``max_bytes`` set, reads at most that many bytes of stdout and then
    terminates the child (deterministic truncation of a hostile stream). Always
    runs with ``stdin`` closed and a non-interactive env so no git call can block
    on a prompt.
    """
    cmd = ["git", *_HARDENING, *args]
    env = _noninteractive_env()
    # Only a clone or a fetch may use a transport. A fetched copy lacks old trees,
    # and no later read may fetch them unasked.
    if not {"clone", "fetch"} & set(args):
        env["GIT_ALLOW_PROTOCOL"] = "none"
    # For a checkout of untrusted files: no filter the machine's configuration
    # names can be picked by them.
    if own_config_only:
        for key in [k for k in env if k.startswith(_INJECTED_CONFIG)]:
            del env[key]
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        env["GIT_CONFIG_GLOBAL"] = os.devnull
    try:
        if max_bytes is None:
            result = subprocess.run(
                cmd, cwd=str(cwd), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout, check=False,
                stdin=subprocess.DEVNULL, env=env,
            )
            return result.returncode, result.stdout
        return _run_bounded(cmd, cwd, timeout=timeout, max_bytes=max_bytes, env=env)
    except (subprocess.SubprocessError, FileNotFoundError, OSError, ValueError):
        return 1, ""


def remote_url(cwd: Path, remote: str = "origin") -> str:
    """The configured URL of ``remote`` (``""`` when absent). Read-only."""
    rc, out = run_git(["remote", "get-url", remote], cwd, timeout=10)
    return out.strip() if rc == 0 else ""


def _kill_tree(proc: subprocess.Popen) -> None:
    """Kill ``proc`` and the processes it started (git on Windows is a launcher around the real git)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=10, check=False)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, subprocess.SubprocessError):  # already gone
        pass
    try:
        proc.kill()
    except OSError:  # pragma: no cover - defensive
        pass


def _run_bounded(
    cmd: list[str], cwd: Path, *, timeout: int, max_bytes: int,
    env: dict[str, str] | None = None,
) -> tuple[int, str]:
    popen_extra: dict = {"start_new_session": True} if os.name != "nt" else {}
    proc = subprocess.Popen(
        cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL, env=env, **popen_extra,
    )
    # A walk that prints little (a history of merges under --no-merges) never reaches the byte cap,
    # so the wall clock is enforced here: past ``timeout`` the child and what it started are killed
    # and the read ends with what was read so far, as it does at the byte cap. ``finished`` (under
    # the lock) keeps a late timer from killing a process that was already reaped.
    lock = threading.Lock()
    finished = False

    def _expire() -> None:
        with lock:
            if not finished:
                _kill_tree(proc)

    timer = threading.Timer(timeout, _expire)
    timer.daemon = True
    timer.start()
    try:
        assert proc.stdout is not None
        raw = proc.stdout.read(max_bytes)
    finally:
        timer.cancel()
        with lock:
            finished = True
            if proc.stdout is not None:
                proc.stdout.close()
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:  # pragma: no cover - defensive
                proc.kill()
    text = raw.decode("utf-8", errors="replace") if raw else ""
    return (0 if raw else 1), text
