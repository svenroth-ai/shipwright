"""Scratch worlds of the grade scenarios: tiny git repositories with fixed identity, dates and bytes.

``build(root, origin_url)`` makes every target a scenario may grade, a bare copy of the main one
(the source of the stand-in clone) and the explicit environment of a run. Files are written as
bytes with LF endings, so the same history comes out on every system.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

_DROPPED_ENV = re.compile(
    r"^(SHIPWRIGHT_|CLAUDE|GH_|GITHUB_|GIT_|PYTHONPATH$)|_PROXY$|TOKEN|SECRET|API_KEY", re.IGNORECASE)
_DEAD_PROXY = "http://127.0.0.1:9"

_PYPROJECT = ('[project]\nname = "sample"\nrequires-python = ">=3.11"\n'
              'dependencies = ["fastapi", "pytest"]\n')
_API = ('from fastapi import FastAPI\n\napp = FastAPI()\n\n'
        '@app.get("/users")\ndef list_users():\n    return []\n\n'
        '@app.get("/orders")\ndef list_orders():\n    return []\n')
_TEST = ('from app.api import app  # noqa\n\ndef test_users_route():\n'
         '    assert "/users" in {r.path for r in app.routes}\n')
_CI = "name: ci\non: [push]\njobs:\n  test:\n    runs-on: ubuntu-latest\n"

_SAMPLE = [
    ("feat: scaffold api (#1)", {"pyproject.toml": _PYPROJECT, "app/api.py": _API}),
    ("test: add api tests (#2)", {"tests/test_api.py": _TEST}),
    ("ci: add github actions (#3)", {".github/workflows/ci.yml": _CI}),
    ("fix: handle empty orders", {"app/api.py": _API + "\n# fixed\n"}),
]
# Every measurable control is full here, so only the honesty gate can hold the headline below A.
_WELL_RUN = _SAMPLE[:1] + [
    ("test: add api tests (#2)", {"tests/test_api.py": _TEST + (
        '\ndef test_orders_route():\n    assert "/orders" in {r.path for r in app.routes}\n')}),
    _SAMPLE[2],
]
_NO_TESTS = [("stuff", {"pyproject.toml": _PYPROJECT, "app/api.py": _API}),
             ("wip", {"notes.txt": "todo\n"})]


def _events(commit: str) -> str:
    first = {"type": "work_completed", "id": "e1", "ts": "2024-01-02T09:00:00+00:00",
             "source": "iterate", "commit": commit, "tests": {"passed": 3, "total": 3},
             "affected_frs": ["FR-01"], "change_type": "fr", "adr_id": "iterate-a"}
    return json.dumps(first) + "\n"


def _records(commit: str) -> list[tuple[str, dict]]:
    return [("chore: seed (#1)", {
        "pyproject.toml": _PYPROJECT, "app/api.py": _API, "shipwright_events.jsonl": _events(commit),
        ".shipwright/compliance/traceability-matrix.md":
            "# Traceability Matrix\n\n| FR | Status |\n|----|--------|\n| FR-01 | ok |\n"})]


def build_env(root: Path) -> dict[str, str]:
    """No inherited keys, no user or system git config, no network."""
    env = {k: v for k, v in os.environ.items() if not _DROPPED_ENV.search(k)}
    home, tmp = root / "home", root / "tmp"
    for directory in (home, tmp):
        directory.mkdir(parents=True, exist_ok=True)
    env.update(
        HOME=str(home), USERPROFILE=str(home), GH_CONFIG_DIR=str(home / "gh"),
        XDG_CONFIG_HOME=str(home / ".config"),
        TMPDIR=str(tmp), TEMP=str(tmp), TMP=str(tmp),
        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
        GIT_ALLOW_PROTOCOL="file", GIT_CEILING_DIRECTORIES=str(root),
        GIT_AUTHOR_NAME="Grade Test", GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="Grade Test", GIT_COMMITTER_EMAIL="test@example.invalid",
        HTTP_PROXY=_DEAD_PROXY, HTTPS_PROXY=_DEAD_PROXY, http_proxy=_DEAD_PROXY, https_proxy=_DEAD_PROXY,
        NO_PROXY="", PYTHONDONTWRITEBYTECODE="1")
    return env


def _git(env: dict[str, str], cwd: Path, *args: str) -> None:
    done = subprocess.run(["git", *args], cwd=str(cwd), env=env, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=60)
    if done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {done.stderr}")


def _repo(env: dict[str, str], path: Path, commits: list[tuple[str, dict]],
          origin_url: str | None = None) -> Path:
    path.mkdir(parents=True)
    _git(env, path, "init", "-q", "-b", "main")
    for key, value in (("commit.gpgsign", "false"), ("core.autocrlf", "false")):
        _git(env, path, "config", key, value)
    for day, (subject, files) in enumerate(commits, start=1):
        for rel, content in files.items():
            (path / rel).parent.mkdir(parents=True, exist_ok=True)
            (path / rel).write_bytes(content.encode("utf-8"))
        _git(env, path, "add", "-A")
        date = f"2024-01-{day:02d}T09:00:00+0000"
        _git({**env, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}, path,
             "commit", "-q", "-m", subject)
    if origin_url:
        _git(env, path, "remote", "add", "origin", origin_url)
    return path


def commit_intent(env: dict[str, str], repo: Path) -> None:
    """Declare a product intent the way the grade reads it: held by the commit.

    The last commit is amended, so the history has as many changes as before. A
    repository without a commit is graded as it lies and needs none.
    """
    intent = repo / ".shipwright" / "planning" / "intent.md"
    intent.parent.mkdir(parents=True, exist_ok=True)
    intent.write_bytes(b"# Intent\n\nPurpose: sample.\n")
    if not list((repo / ".git" / "refs" / "heads").glob("*")):
        return
    _git(env, repo, "add", ".shipwright/planning/intent.md")
    date = "2024-01-09T09:00:00+0000"
    _git({**env, "GIT_COMMITTER_DATE": date}, repo, "commit", "-q", "--amend", "--no-edit")


_HARNESS_OWN = ("calls.jsonl", "spec.json", "tmp")  # tmp is judged on its own: it must stay empty


def tree_digest(root: Path) -> str:
    """One hash over the world: targets (``.git`` included), the clone source and the fake home."""
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.relative_to(root).parts[0] in _HARNESS_OWN:
            continue
        digest.update(path.relative_to(root).as_posix().encode())
        if path.is_file():
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


@dataclass
class World:
    """What ``golden_trace.collect`` reads (``repo``, ``origin``, ``root``, the stub log) plus the targets."""

    root: Path
    repo: Path
    origin: Path
    targets: dict[str, Path]
    env: dict[str, str]

    @property
    def log(self) -> Path:
        return self.root / "calls.jsonl"

    def gh_argv_log(self) -> list[dict]:
        if not self.log.is_file():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def gh_state(self) -> dict:
        return {}


def build(root: Path, origin_url: str) -> World:
    root.mkdir(parents=True, exist_ok=True)
    env = build_env(root)
    base = root / "targets"
    sample = _repo(env, base / "sample-project", _SAMPLE, origin_url)
    targets = {
        "sample": sample,
        "managed": _repo(env, base / "managed-project", _records("")),
        "stale": _repo(env, base / "stale-project", _records("0123456789abcdef")),
        "no-tests": _repo(env, base / "no-tests-project", _NO_TESTS),
        "well-run": _repo(env, base / "well-run-project", _WELL_RUN),
        "empty": _repo(env, base / "empty-project", []),
        "intent": base / "with-intent" / "sample-project",
        "plain-dir": base / "plain-dir",
    }
    shutil.copytree(sample, targets["intent"])
    commit_intent(env, targets["intent"])
    targets["plain-dir"].mkdir()
    origin = root / "origin.git"
    _git(env, root, "clone", "-q", "--bare", str(sample), str(origin))
    return World(root=root, repo=sample, origin=origin, targets=targets, env=env)
