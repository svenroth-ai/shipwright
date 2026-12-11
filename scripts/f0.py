#!/usr/bin/env python3
"""MAINTAINER TOOL (not shipped): the ONE entry point for a local F0 run of our own repos.

    uv run C:/01_Development/shipwright/scripts/f0.py --repo <worktree> --run-id <id> [--full] [--collect <report>]... [-- <cmd>]

Tries WSL first (``f0_wsl.py``); exit 75 falls back to a native run. With ``--iterate-checkpoint``,
exit 76 can create one local commit of explicitly staged work in an iterate worktree and retry once.
0 green | 1 red | 76 unresolved working-tree changes | 77 setup / WSL ended mid-run (read the result file).
Native fallback: a repo with the suite runner uses it; any other repo runs ``-- <cmd>`` or ``npm test``.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
from pathlib import Path

import f0_wsl


def native_run(a) -> int:
    repo = a.repo.resolve()
    runner = repo / "shared/scripts/tools/run_test_suite.py"
    if runner.is_file():
        argv = ["uv", "run", "python", str(runner), "--project-root", str(repo), "--run-id", a.run_id] + (["--full"] if a.full else [])
        return subprocess.run(argv, cwd=repo).returncode  # noqa: S603
    if a.cmd:
        exe = shutil.which(a.cmd[0])  # npm is npm.cmd on Windows: resolve it the way a shell would
        if not exe:
            print(f"f0: native fallback cannot find {a.cmd[0]!r} on PATH", file=sys.stderr)
            return 77
        try:
            return subprocess.run([exe, *a.cmd[1:]], cwd=repo).returncode  # noqa: S603
        except OSError as exc:
            print(f"f0: native fallback could not start {a.cmd[0]!r}: {exc}", file=sys.stderr)
            return 77
    npm, rc, found = shutil.which("npm"), 0, False
    if not npm:
        print("f0: native fallback needs npm on PATH", file=sys.stderr)
        return 77
    for sub in (".", "server", "client"):
        pkg = repo / sub / "package.json"
        if pkg.is_file() and '"test"' in pkg.read_text(encoding="utf-8", errors="replace"):
            found = True
            rc = subprocess.run([npm, "test", "--silent"], cwd=repo / sub).returncode or rc  # noqa: S603
    if not found:
        print("f0: no test script found", file=sys.stderr)
        return 77
    return rc


def iterate_checkpoint(repo: Path, run_id: str) -> str:
    """Commit only the index; never stage files, disable hooks or rewrite history."""
    git = f0_wsl.git
    git_dir = Path(git(repo, "rev-parse", "--absolute-git-dir")).resolve()
    common = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()
    branch = git(repo, "symbolic-ref", "HEAD")
    if (git_dir == common or not branch.startswith("refs/heads/iterate/")
            or Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo):
        raise RuntimeError("use the root of a linked worktree on an iterate/* branch")
    operations = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge", "sequencer", "BISECT_START")
    if any((git_dir / op).exists() for op in operations):
        raise RuntimeError("finish the Git operation before starting F0")
    if git(repo, "diff", "--name-only", "-z", "--ignore-submodules=none", "--") or git(
        repo, "ls-files", "--others", "--exclude-standard", "-z",
    ):
        raise RuntimeError("stage the intended files by path and remove or ignore unrelated untracked files")
    paths = git(repo, "diff", "--cached", "--name-only", "--no-renames", "--diff-filter=d", "-z", "--")
    for path in paths.split("\0"):
        name = Path(path).name.lower()
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            raise RuntimeError("environment files with possible credentials must not enter a checkpoint")
    try:
        git(repo, "commit", "-m", f"chore(f0): checkpoint staged iterate work ({run_id})")
    except (RuntimeError, OSError) as exc:
        raise RuntimeError(f"Git commit failed; inspect any changes left by hooks: {exc}") from exc
    return git(repo, "rev-parse", "HEAD")


def main() -> int:
    a = f0_wsl.parse_args(checkpoint_option=True)
    if a.iterate_checkpoint and any(k in os.environ for k in (
        "GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM",
    )):
        print("f0: clear Git repository, index and configuration overrides before checkpointing", file=sys.stderr)
        return f0_wsl.RC_SETUP
    rc = f0_wsl.main(a)
    if rc == f0_wsl.RC_DIRTY and a.iterate_checkpoint:
        try:
            checkpoint = iterate_checkpoint(a.repo.resolve(), a.run_id)
        except (RuntimeError, OSError) as exc:
            print(f"f0: checkpoint refused: {exc}", file=sys.stderr)
            return rc
        print(f"f0: testing local iterate checkpoint {checkpoint[:12]}", flush=True)
        rc = f0_wsl.main(a, expected_head=checkpoint)
    if rc == f0_wsl.RC_INPUT_CHANGED:
        return f0_wsl.RC_DIRTY
    if rc != f0_wsl.RC_NATIVE:
        return rc
    print("f0: WSL not usable - running F0 natively on Windows", file=sys.stderr)
    if a.collect:
        print("f0: note: --collect is ignored on the native path (reports are already where Windows wrote them)", file=sys.stderr)
    rc = native_run(a)
    status = "green" if rc == 0 else "setup-error" if rc == 77 else "red"
    try:  # an honest record that THIS run was native, not WSL; never lets a bookkeeping error change the exit code
        main_root = Path(f0_wsl.git(a.repo.resolve(), "rev-parse", "--path-format=absolute", "--git-common-dir")).parent
        out = main_root / ".shipwright" / "runs" / "f0-wsl" / f"{a.run_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"executor": "windows-native", "status": status, "run_id": a.run_id,
                                   "exit_code": rc, "certified": False,
                                   "note": "native fallback; evidence is whatever the native run itself wrote"}, indent=2), encoding="utf-8")
    except (RuntimeError, OSError) as exc:
        print(f"f0: result file not written: {exc}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
