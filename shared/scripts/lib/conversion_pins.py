"""The prose-pin search, "break the prose" (campaign dfp-generator, unit G5; programme rule P11).

A test is a *pin* when it fails once the plugin's prose is replaced by a placeholder. The list is found by breaking,
never by grep: :func:`seed` is only the cheap first guess (which test files name a prose path). :func:`break_and_run`
does the real measurement in a THROWAWAY git worktree (the live tree is never touched): every prose file of the
definition becomes one line ``PLACEHOLDER``, then each test root runs in its own pytest process (the repo's one-root rule),
optionally limited to files already known as pins. Heavy when run over whole roots: the operator runs it, not F0.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from lib.conversion_definition_prose import covered_by, prose_files
from lib.conversion_repo_view import open_view

__all__ = ["PIN_EXTRA_ROOTS", "PLACEHOLDER", "break_and_run", "failures_from_junit", "group_files_by_root", "pin_roots", "report", "seed"]

PLACEHOLDER = "PLACEHOLDER\n"
_SHA = re.compile(r"^[0-9a-f]{40}$")
#: Test roots searched for pins besides the plugin's own: shared tests pin a plugin's prose too (dfp-grade: pins.json said 0 test files although
#: shared tests pinned its text). They are searched for pins only; the definition's ``test_roots`` stay the plugin's own, so no other check sees them.
PIN_EXTRA_ROOTS = ("shared/tests",)


def pin_roots(definition: dict, view) -> list[str]:
    """The definition's test roots plus ``PIN_EXTRA_ROOTS`` that exist in ``view`` and are not inside a root already listed."""
    roots = list(definition["test_roots"])
    extra = [r for r in PIN_EXTRA_ROOTS if view.is_dir(r) and not covered_by(r, roots) and r not in roots]
    return roots + extra


def seed(definition: dict, view) -> list[str]:
    """Test files of the definition's roots that name a prose file or its directory (the P11 grep that only seeds the list)."""
    names = {p.rsplit("/", 1)[-1] for p in prose_files(definition, view)}   # file names only: a directory name ("references") is too common
    if not names:
        raise ValueError("the definition names no prose file in this view")
    return view.grep_files("|".join(re.escape(n) for n in sorted(names)), pin_roots(definition, view))


def group_files_by_root(files: list[str], roots: list[str]) -> dict[str, list[str]]:
    """``{root: [files]}``: each file under the longest root that holds it; a file under no root is an error (named)."""
    out: dict[str, list[str]] = {}
    for f in files:
        holders = [r for r in roots if covered_by(f, [r])]
        if not holders:
            raise ValueError(f"{f} lies under none of the test roots {roots}")
        out.setdefault(max(holders, key=len), []).append(f)
    return out


def failures_from_junit(xml_text: str, root: str) -> list[tuple[str, str]]:
    """``[(file, test name)]`` of failed or errored cases of an xunit1 report (file: repo-relative, ``root`` only names the run)."""
    out = []
    for case in ET.fromstring(xml_text).iter("testcase"):
        if case.find("failure") is None and case.find("error") is None:
            continue
        f = (case.get("file") or "").replace("\\", "/")   # xunit1 reports it relative to pytest's rootdir = the repo root
        name = f"{case.get('classname', '')}::{case.get('name', '?')}"   # the class stays in the identity: two classes may share a method name
        out.append((f or case.get("classname", "?"), name))
    return out


def _run_tree(cmd: list[str], cwd: Path, timeout: int) -> subprocess.CompletedProcess:
    """``subprocess.run`` that kills the WHOLE process tree on a timeout (uv starts pytest as a child that would survive)."""
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    env = {k: v for k, v in os.environ.items()   # the tests run in the throwaway: no pointer to the operator's live project or session
           if k == "SHIPWRIGHT_F0_LEASE_HELD" or not k.startswith(("SHIPWRIGHT_", "CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_ROOT"))}   # the held host-pool slot stays known to nested runners
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, **kw)
    try:
        out, err = proc.communicate(timeout=timeout)
    except BaseException:   # a timeout, Ctrl+C or any error: nothing may keep running in the worktree about to be removed
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:   # it ended between the timeout and the kill: keep the original exception
                pass
        proc.communicate()
        raise
    # Bytes in, decoded here (utf-8, bad bytes replaced) like check_plugin_conversion.run_tree; no text-mode Popen arguments.
    return subprocess.CompletedProcess(cmd, proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace"))


#: How one pytest process is started inside the throwaway worktree: this monorepo's project environment. A repository
#: with another setup passes its own command (``--pytest-cmd``); the targets and pytest options are appended.
DEFAULT_PYTEST_CMD = ["uv", "run", "--extra", "dev", "python", "-m", "pytest"]


def _run_root(worktree: Path, root: str, files: list[str] | None, timeout: int, pytest_cmd: list[str] | None = None) -> tuple[list[tuple[str, str]], str]:
    with tempfile.TemporaryDirectory(prefix="pins-") as tmp:
        xml = Path(tmp) / "r.xml"
        targets = files if files is not None else [root]
        cmd = [*(pytest_cmd or DEFAULT_PYTEST_CMD), *targets, "-q", "-p", "no:cacheprovider", "--rootdir", ".", "-o", "junit_family=xunit1",
               "--maxfail=1000000", "--continue-on-collection-errors", f"--junitxml={xml}"]   # a configured -x must not cut the measurement short
        done = _run_tree(cmd, worktree, timeout)
        tail = (done.stdout or "").strip().splitlines()[-1:] or [f"exit {done.returncode}"]
        err_tail = (done.stderr or "")[-300:]
        if done.returncode not in (0, 1):   # 2 interrupted / collection stopped, 3 internal error, 4 usage, 5 nothing collected
            raise RuntimeError(f"pytest for {root} did not finish (exit {done.returncode}), so its failures are not a pin list: {tail[0]} {err_tail}")
        if not xml.exists():
            raise RuntimeError(f"pytest for {root} produced no report (exit {done.returncode}): {(done.stderr or done.stdout)[-400:]}")
        try:
            return failures_from_junit(xml.read_text(encoding="utf-8"), root), tail[0]
        except ET.ParseError as exc:
            raise RuntimeError(f"pytest for {root} wrote a malformed report: {exc}") from exc


def break_and_run(definition: dict, repo_root: Path | str, commit: str | None = None, only_files: list[str] | None = None,
                  timeout: int = 7200, baseline: bool = False, pytest_cmd: list[str] | None = None) -> dict:
    """Break the prose at ``commit`` (default: the definition's ``base_commit``, else HEAD) in a throwaway worktree and run
    the roots one at a time. ``only_files`` (the known pin files) limits each root to those files. ``baseline`` first runs the
    same selection unbroken and drops what already fails there (doubles the run). A run that does not finish (exit other than
    0/1, a timeout, no report) raises: its failures would not be a pin list. ``pytest_cmd`` replaces the default start command.
    Returns :func:`report`."""
    repo = Path(repo_root).resolve()
    commit = commit or definition.get("base_commit") or "HEAD"
    if not _SHA.match(commit):   # a name (HEAD, a branch): pin it, so the prose list and the worktree read one tree
        done = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", f"{commit}^{{commit}}"], capture_output=True, text=True)
        if done.returncode != 0:
            raise ValueError(f"{commit!r} is not a commit of {repo}")
        commit = done.stdout.strip()
    at_commit = open_view(repo, commit)
    files = prose_files(definition, at_commit)
    roots = pin_roots(definition, at_commit)   # the plugin's own roots and the shared tests
    if not files:
        raise ValueError("the definition names no prose file at this commit")
    with tempfile.TemporaryDirectory(prefix="break-prose-", ignore_cleanup_errors=True) as tmp:
        wt = Path(tmp) / "wt"
        added = subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach", str(wt), commit], capture_output=True, text=True)
        if added.returncode != 0:
            raise RuntimeError(f"git worktree add failed: {(added.stderr or added.stdout).strip()[:300]}")
        try:
            plan = group_files_by_root(only_files, roots) if only_files is not None else {r: None for r in roots}
            known, extra = set(), ([pytest_cmd] if pytest_cmd else [])
            for root, fs in (plan.items() if baseline else []):
                known.update(_run_root(wt, root, fs, timeout, *extra)[0])
            for rel in files:
                target = wt / rel
                if target.is_symlink() or wt.resolve() not in target.resolve().parents:
                    raise ValueError(f"{rel} is a link or leaves the throwaway worktree; refusing to write it")
                target.write_text(PLACEHOLDER, encoding="utf-8")
            results, tails = [], {}
            for root, fs in plan.items():
                failed, tails[root] = _run_root(wt, root, fs, timeout, *extra)
                results += [x for x in failed if x not in known and x not in results]   # nested roots may report one test twice
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"pytest timed out after {timeout} s: {exc.cmd}") from exc
        finally:
            gone = subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True, text=True)
            if gone.returncode != 0:   # a surviving child may hold files open: leave no registered stale worktree behind
                shutil.rmtree(wt, ignore_errors=True)
                subprocess.run(["git", "-C", str(repo), "worktree", "prune"], capture_output=True, text=True)
    return {**report(results), "prose_files": len(files), "roots": tails, "commit": commit, "baseline_failures": len(known),
            "baseline_failed": report(sorted(known))["pinned_files"]}   # named, never only counted: a subtracted red test stays visible


def report(failures: list[tuple[str, str]]) -> dict:
    """The pin list: the failing tests grouped by file."""
    by_file: dict[str, list[str]] = {}
    for f, t in failures:
        by_file.setdefault(f, []).append(t)
    return {"pinned_files": {f: sorted(ts) for f, ts in sorted(by_file.items())}, "files": len(by_file), "tests": len(failures)}
