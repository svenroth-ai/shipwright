"""Real-git helpers for the tests of the two local views (agent-docs C1)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts" / "tools"))

from lib.local_views import LOCAL_VIEWS  # noqa: E402

HANDOFF, INBOX = LOCAL_VIEWS
RULES = "".join(f"/{rel}\n" for rel in LOCAL_VIEWS)


def git(root: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", check=False)
    assert not check or done.returncode == 0, done.stderr
    return done.stdout.strip()


def write(root: Path, rel: str, text: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(text, encoding="utf-8", newline="\n")


def tracked(root: Path, rel: str) -> bool:
    return bool(git(root, "ls-files", "--", rel))


def project(tmp_path: Path, *, ignore: str = RULES) -> Path:
    """A customer project that still commits both views."""
    root = tmp_path / "proj"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    for key, value in (("user.email", "t@example.invalid"), ("user.name", "t"), ("core.autocrlf", "false")):
        git(root, "config", key, value)
    write(root, HANDOFF, "handoff v1\n")
    write(root, INBOX, "inbox v1\n")
    write(root, "app.txt", "app\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "chore: initial")
    write(root, ".gitignore", f"/.shipwright/runtime/\n{ignore}")
    git(root, "add", ".gitignore")
    git(root, "commit", "-qm", "chore: ignore rules")
    git(root, "update-ref", "refs/remotes/origin/main", "main")  # two trunk names: the merge base resolves
    return root
