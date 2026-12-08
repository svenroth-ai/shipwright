"""Throwaway git repositories for the `scripts/commit_checks.py` tests."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "commit_checks.py"


def _load_subject():
    spec = importlib.util.spec_from_file_location("_commit_checks_subject", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["_commit_checks_subject"] = module
    spec.loader.exec_module(module)
    return module


commit_checks = _load_subject()


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """No inherited git redirection, and no CI event of the run that executes these tests."""
    env = {
        k: v for k, v in os.environ.items()
        if not k.startswith(("GIT_", "SHIPWRIGHT_PR_")) and k not in ("GITHUB_ACTIONS", "GITHUB_EVENT_NAME")
    }
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    env.update(extra or {})
    return env


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=repo, env=clean_env(), check=check,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def init_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.name", "Tester")
    git(path, "config", "user.email", "tester@example.invalid")
    commit(path, "chore: start")
    return path


def commit(repo: Path, message: str, *, author: str | None = None) -> None:
    extra = [f"--author={author}"] if author else []
    git(repo, "commit", "-q", "--allow-empty", "-m", message, *extra)


def stage(repo: Path, relative: str, text: str = "x\n") -> None:
    target = repo / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    git(repo, "add", "-f", "--", relative)


def run_check(repo: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=repo, env=clean_env(env),
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
