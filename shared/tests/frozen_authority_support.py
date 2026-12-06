"""Shared helpers of the frozen-file-authority tests: constants, the delta builder and a real git repo fixture."""

from __future__ import annotations

import json
import subprocess

RUN = "iterate-2026-12-06-x"
PROSE = "plugins/shipwright-changelog/skills/changelog/references/manifest-sync.md"
TRACE = "plugins/shipwright-changelog/tests/golden/S15.trace.json"
HELPER = "plugins/shipwright-changelog/tests/golden/test_seeded_regressions.py"
GUARD = "plugins/shipwright-changelog/tests/golden/test_trace_freeze.py"
BRIEF = ".shipwright/planning/campaigns/b-BRIEF.md"
BRIEF_TEXT = "| FC-1 | A1a | plugins/shipwright-changelog/tests/golden/*.py, plugins/x/y.md | decision D3 |\n| FC-2 | * | other/** | D4 |\n"


def d(path, kind=None, ref="r", **extra):
    out = {"scenario": path, "field": "sha256", "before": "a", "after": "b", "approver": "x", "date": "2026-12-06"}
    if "cites" in extra:
        out["cites"] = extra.pop("cites")
    if kind:
        out["authority"] = {"kind": kind, "ref": ref, **extra}
    return out


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, text=True)


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


DELTAS = "plugins/shipwright-changelog/tests/golden/approved_deltas.json"
LOCK = "plugins/shipwright-changelog/tests/golden/golden.lock.json"


def make_repo(tmp_path, monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_LOOP_UNIT_ID", raising=False)
    git(tmp_path, "init", "-b", "main")
    write(tmp_path, BRIEF, BRIEF_TEXT)
    write(tmp_path, DELTAS, "[]\n")
    write(tmp_path, TRACE, "{}"+chr(10))
    write(tmp_path, "conftest.py", "a = 1"+chr(10))
    write(tmp_path, "plugins/shipwright-changelog/pyproject.toml", "[project]"+chr(10))
    write(tmp_path, LOCK, json.dumps({"files": {"conftest.py": "x", "plugins/shipwright-changelog/pyproject.toml": "y", TRACE: "z"}}))   # what the freeze locked
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-m", "base")
    git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")  # the base finder trusts a trunk only when two names agree
    git(tmp_path, "checkout", "-b", "iterate/x")
    return tmp_path


def commit_deltas(root, deltas, extra=None):
    write(root, DELTAS, json.dumps(deltas))
    for rel, text in (extra or {}).items():
        write(root, rel, text)
    git(root, "add", "-A")
    git(root, "commit", "-m", "change")
