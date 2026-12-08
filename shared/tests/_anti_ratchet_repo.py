"""Real-git helpers for the ``test_anti_ratchet_check_new_*`` modules."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "shared" / "scripts" / "hooks" / "anti_ratchet_check.py"
BASELINE = "shipwright_bloat_baseline.json"


def load(script: Path):
    """The script as a module: run in this process, so the coverage gate sees the lines it executes."""
    spec = importlib.util.spec_from_file_location(f"_under_test_{script.stem}", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECKER = load(SCRIPT)

def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(repo), check=check, capture_output=True, text=True)


def lines(repo: Path, rel: str, count: int, tag: str = "x") -> None:
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes("".join(f"{tag}{i}\n" for i in range(count)).encode())


def baseline(repo: Path, **current: int) -> None:
    entries = [{"path": f"{name}.py", "limit": 300, "current": n} for name, n in current.items()]
    (repo / BASELINE).write_text(json.dumps({"version": 1, "entries": entries}), encoding="utf-8")


def commit(repo: Path, message: str = "c") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-verify", "-m", message)
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def make_repo(tmp_path: Path) -> Path:
    """``listed.py`` is over the limit and listed; ``debt.py`` is over and NOT listed."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "T")
    git(root, "config", "core.autocrlf", "false")
    lines(root, "listed.py", 310, "l")
    lines(root, "debt.py", 320, "d")
    lines(root, "small.py", 300, "s")
    baseline(root, listed=310)
    commit(root, "initial")
    return root


def check(repo: Path, *extra: str) -> subprocess.CompletedProcess:
    out, err = io.StringIO(), io.StringIO()
    argv = ["--project-root", str(repo), "--json", *extra]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = CHECKER.main(argv)
        except SystemExit as exc:   # argparse refusing the arguments
            code = exc.code
    return subprocess.CompletedProcess(argv, code, out.getvalue(), err.getvalue())


def refused(result: subprocess.CompletedProcess) -> list[str]:
    return [row["path"] for row in json.loads(result.stdout.splitlines()[-1]).get("unlisted", [])]
