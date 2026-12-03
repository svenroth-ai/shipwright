"""A throwaway git repository holding one plugin and its definition, for the conversion-campaign tests (G6)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[3] / "shared" / "tests" / "fixtures" / "conversion_definitions" / "grade.json"
Q1 = ("shared/scripts/tools/verifiers/pre_build_ac_check.py", "shared/scripts/lib/ac_record.py", "shared/scripts/lib/ac_decision.py")
ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.test", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.test"}


def git(root: Path, *args: str) -> str:
    import os
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env={**os.environ, **ENV}, check=True)
    return r.stdout.strip()


def definition() -> dict:
    d = json.loads(FIXTURE.read_text(encoding="utf-8"))
    d.pop("base_commit", None)
    return d


def _paths(d: dict) -> list[str]:
    out = [d["plugin_root"], d["skill_path"], *d["prose_inputs"], *d["runtime_inputs"], *d["test_roots"], *d["other_plugin_callers"]]
    return out + [s["path"] for s in d["enforcement_sources"]]


def make_repo(root: Path, *, q1: bool = True, with_remote: bool = False) -> dict:
    """Create the repo at ``root`` on ``main`` with every path the definition names; return the definition."""
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q", "-b", "main")
    d = definition()
    files = {p: "x\n" for p in _paths(d)}
    for p in files:
        target = root / p
        if "." in Path(p).name:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("grade.py shipwright-grade\n", encoding="utf-8")
        else:
            target.mkdir(parents=True, exist_ok=True)
            (target / "keep.txt").write_text("k\n", encoding="utf-8")
    for a in Q1 if q1 else ():
        (root / a).parent.mkdir(parents=True, exist_ok=True)
        (root / a).write_text("# q1\n", encoding="utf-8")
    (root / "plugins" / "shipwright-grade" / "conversion_definition.json").write_text(json.dumps(d, indent=2), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "base")
    if with_remote:
        bare = root.parent / (root.name + "-origin.git")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
        git(root, "remote", "add", "origin", str(bare))
        git(root, "push", "-q", "origin", "main")
        git(root, "fetch", "-q", "origin")
    return d
