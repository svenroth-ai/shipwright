"""Test-side launcher: ``python launcher.py <spec.json> <grade arguments...>``.

``grade.main()`` passes neither test seam, so a scenario cannot run the command line as it is
without reaching GitHub. This launcher calls ``grade.run`` with a stand-in ``gh`` and a stand-in
for the one network clone, and writes both argument lists to the log named in the spec. A real
``gh`` process is logged and refused, a networked ``git`` command outside the seam and any program that is not
``git`` are logged, and a socket is logged and refused, so a call that bypasses the seams shows up instead of
staying invisible. Loopback is refused too: a change that starts an event loop on Windows (``socketpair`` connects
to localhost) would show up as a socket record although nothing left the machine.

The spec: ``{"log": path, "gh": "public"|"private"|"internal"|"absent"|..., "junit": bool,
"clones": {url: bare repository path}}``. Any ``gh`` value but ``absent`` is what the visibility question answers.
"""

from __future__ import annotations

import hashlib
import json
import socket
import subprocess
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[2] / "scripts" / "tools"
_REAL_POPEN = subprocess.Popen
UNANSWERED = 99  # exit code logged for a gh call the stand-in does not know
UNSEAMED = 98  # exit code logged for any call past the seams: a real gh, networked git, another program, a socket
_GIT_NETWORK = frozenset({"clone", "fetch", "ls-remote", "pull", "push"})

_JUNIT = ('<testsuite tests="4" failures="1" errors="0" skipped="0">'
          '<testcase name="a"/><testcase name="b"/><testcase name="c"/>'
          '<testcase name="d"><failure message="x"/></testcase></testsuite>\n')
_SARIF = {"version": "2.1.0", "runs": [{
    "tool": {"driver": {"name": "scanner", "rules": [
        {"id": "r1", "properties": {"security-severity": "8.1"}}]}},
    "results": [{"ruleId": "r1", "level": "error", "message": {"text": "x"}}]}]}
_CHECK = {"__typename": "CheckRun", "name": "test", "conclusion": "SUCCESS",
          "checkSuite": {"app": {"slug": "github-actions"}}}


def _graphql(args: list[str]) -> dict:
    if any(a.startswith("branch=") for a in args):
        commits = [{"associatedPullRequests": {"nodes": [{"merged": m}]}}
                   for m in (True, True, True, False)]
        return {"data": {"repository": {"ref": {"target": {"history": {"nodes": commits}}}}}}
    rollup = {"statusCheckRollup": {"contexts": {"nodes": [_CHECK]}}}
    prs = [{"mergeCommit": rollup}, {"mergeCommit": {"statusCheckRollup": None}}]
    return {"data": {"repository": {"pullRequests": {"nodes": prs}}}}


def _answer(args: list[str], spec: dict) -> str:
    if args[:2] == ["repo", "view"]:
        if args[-1] == "visibility":
            return json.dumps({"visibility": spec["gh"].upper()})
        return json.dumps({"defaultBranchRef": {"name": "main"}})
    if args[:2] == ["run", "list"]:
        return json.dumps([{"databaseId": 5}])
    if args[:2] == ["run", "download"]:
        if spec["junit"]:
            Path(args[-1], "junit.xml").write_text(_JUNIT, encoding="utf-8")
        return ""
    if args[:2] == ["api", "graphql"]:
        return json.dumps(_graphql(args))
    if args[0] == "api" and "/code-scanning/analyses/" in args[1]:
        return json.dumps(_SARIF)
    if args[0] == "api" and "/code-scanning/analyses?" in args[1]:
        return json.dumps([{"id": 7}])
    raise LookupError(f"the stand-in gh has no answer for {args}")


def _logged(args: list[str]) -> list[str]:
    """The argument list as the trace keeps it: a temp directory and a query text become placeholders.

    ``-b <branch>`` is written as one ``-b=<branch>`` entry: the trace recorder masks the value after
    a bare ``-b`` (a pull request body for other plugins), which would hide a changed branch here.
    """
    out = list(args)
    if out[:2] == ["run", "download"]:
        out[-1] = "<download-dir>"
    if "-b" in out:
        at = out.index("-b")
        out[at:at + 2] = [f"-b={out[at + 1]}"]
    return [f"query=<sha256:{hashlib.sha256(a[6:].encode()).hexdigest()[:12]}>"
            if a.startswith("query=") else a for a in out]


def _record(spec: dict, argv: list[str], exit_code: int) -> None:
    with open(spec["log"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"argv": argv, "exit": exit_code}) + "\n")


def _networked_git(cmd: list[str]) -> bool:
    """A git command that talks to a remote. The seam's own copy of a ``file://`` source does not."""
    if any(a.startswith("file://") for a in cmd):
        return False
    if _GIT_NETWORK & set(cmd[1:]) or "submodule" in cmd:
        return True
    if any(a == "--remote" or a.startswith("--remote=") for a in cmd):
        return True
    return "remote" in cmd and bool({"show", "prune", "update"} & set(cmd))


def _guard(log: dict) -> type:
    class Guarded(_REAL_POPEN):
        """Every ``subprocess`` helper starts through ``Popen``, so this sees them all."""

        def __init__(self, cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)):
                words = [str(c) for c in cmd]
                program = Path(words[0]).stem.lower()
                if program == "gh":
                    _record(log, ["gh", *words[1:]], UNSEAMED)  # logged first: the command may swallow the error
                    raise AssertionError(f"a real gh call left the seam: {words}")
                if program != "git" or _networked_git(words):
                    _record(log, [program, *words[1:]], UNSEAMED)
            else:
                _record(log, ["shell", str(cmd)], UNSEAMED)
            super().__init__(cmd, *args, **kwargs)

    return Guarded


def _no_sockets(log: dict):
    """What replaces name lookup, connect and sendto: logged first, because the refusal may be swallowed."""

    def refuse(*args, **kwargs):
        if args and isinstance(args[0], socket.socket):
            target = args[-1]  # a socket method: the address comes last
        else:
            target = args[0] if args else kwargs
        _record(log, ["socket", str(target)], UNSEAMED)
        raise OSError(f"a golden run has no network: {target}")

    return refuse


def main(argv: list[str]) -> int:
    spec = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    # before the command is imported: a name bound at import time (`from subprocess import Popen`) is guarded too
    subprocess.Popen = _guard(spec)
    refuse = _no_sockets(spec)
    socket.getaddrinfo = socket.gethostbyname = socket.gethostbyname_ex = refuse
    socket.socket.connect = socket.socket.connect_ex = socket.socket.sendto = refuse
    sys.path.insert(0, str(_TOOLS))
    import grade
    from gh_bridge import GhResult

    def gh(args, *, timeout=30):
        if spec["gh"] == "absent":
            _record(spec, ["gh", *_logged(args)], 127)
            return GhResult(ok=False, error="not_found")
        try:
            stdout = _answer(list(args), spec)
        except LookupError:
            _record(spec, ["gh", *_logged(args)], UNANSWERED)
            raise
        _record(spec, ["gh", *_logged(args)], 0)
        return GhResult(ok=True, stdout=stdout)

    def clone_git(args, cwd, *, timeout=30):
        url, dest = args[-2], args[-1]
        source = spec["clones"].get(url)
        _record(spec, ["git", *args[:-1], "<clone-dest>"], 0 if source else 128)
        if not source:
            return 128, ""
        history = next(a for a in args if a.startswith("--filter="))
        for command in (
                ["git", "clone", "-q", history, "--no-tags", "--single-branch",
                 Path(source).as_uri(), dest],
                ["git", "-C", dest, "remote", "set-url", "origin", url]):
            subprocess.run(command, check=True, capture_output=True, timeout=timeout)
        return 0, ""

    return grade.run(argv[1:], gh=gh, clone_git=clone_git)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
