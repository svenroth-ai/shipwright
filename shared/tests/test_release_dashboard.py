"""The release's dashboard: names the release, caps its rows, is not rewritten afterwards (agent-docs C1)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.append(str(Path(__file__).resolve().parent))

from _compliance_refresh_fixtures import git, seed_repo  # noqa: E402
from lib.release_dashboard_header import is_release_dashboard  # noqa: E402
from tools import refresh_compliance_docs as docs  # noqa: E402
from tools import release_dashboard  # noqa: E402

TOOL = REPO_ROOT / "shared" / "scripts" / "tools" / "update_build_dashboard.py"


def _events(root: Path, count: int) -> None:
    lines = [json.dumps({"type": "work_completed", "source": "iterate", "id": f"evt-{n}",
                         "ts": f"2026-01-01T00:{n // 60:02d}:{n % 60:02d}Z", "intent": "feature",
                         "description": f"change number {n:03d}"}) for n in range(count)]
    (root / "shipwright_events.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)


def _project(tmp_path: Path, count: int = 30) -> Path:
    assert _git(tmp_path, "init", "-q").returncode == 0
    _events(tmp_path, count)
    return tmp_path


@pytest.mark.covers("FR-01.11/AC132")
def test_the_release_dashboard_names_the_release_and_lists_the_newest_twenty(tmp_path):
    root = _project(tmp_path)

    assert release_dashboard.stage(root, "v1.2.3", _git) is None

    text = (root / release_dashboard.REL).read_text(encoding="utf-8")
    header = text.splitlines()[1]
    assert header.endswith("| Release: v1.2.3 (changelog)") and "Session:" not in header and "Run:" not in header
    assert "## Recent Changes (30 iterations, newest 20 shown)" in text
    assert "change number 029" in text and "change number 010" in text and "change number 009" not in text
    assert _git(root, "diff", "--cached", "--name-only").stdout.split() == [release_dashboard.REL]


@pytest.mark.covers("FR-01.11/AC132")
def test_a_changelog_phase_update_leaves_a_release_dashboard_alone(tmp_path):
    root = _project(tmp_path, 3)
    assert release_dashboard.stage(root, "v1.2.3", _git) is None
    before = (root / release_dashboard.REL).read_bytes()
    _events(root, 5)

    for phase, unchanged in (("changelog", True), ("test", False)):
        done = subprocess.run([sys.executable, str(TOOL), "--project-root", str(root), "--phase", phase],
                              capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stderr
        assert ((root / release_dashboard.REL).read_bytes() == before) is unchanged
    assert not is_release_dashboard(root)


@pytest.mark.covers("FR-01.11/AC132")
def test_a_producer_failure_keeps_the_committed_dashboard_and_never_stops_the_release(tmp_path):
    root = _project(tmp_path, 3)
    (root / ".shipwright" / "agent_docs").mkdir(parents=True)
    (root / release_dashboard.REL).write_text("the committed one\n", encoding="utf-8")

    def refusing(_root, *_args):
        return subprocess.CompletedProcess([], 1, "", "index locked")

    problem = release_dashboard.stage(root, "v1.2.3", refusing)
    delivered = release_dashboard.report({"status": "ok", "evidence_pathspec": ["a"]}, problem)

    assert (root / release_dashboard.REL).read_text(encoding="utf-8") == "the committed one\n"
    assert delivered["status"] == "ok" and delivered["evidence_pathspec"] == ["a"]
    assert "index locked" in delivered["dashboard_problem"]
    assert release_dashboard.report({"status": "ok"}, None)["evidence_pathspec"] == [release_dashboard.REL]


@pytest.mark.covers("FR-01.11/AC132")
@pytest.mark.parametrize("committed", [True, False], ids=["committed-dashboard", "no-dashboard-yet"])
@pytest.mark.parametrize("outcome", ["refused", "crashed"])
def test_a_release_that_is_not_delivered_leaves_the_dashboard_as_it_was(tmp_path, monkeypatch, capsys, outcome, committed):
    root = seed_repo(tmp_path / "repo")
    path = root / release_dashboard.REL
    git(root, "rm", "-q", "--ignore-unmatch", "--", release_dashboard.REL)
    if committed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("the committed one" + chr(10), encoding="utf-8", newline="")
        git(root, "add", "-f", release_dashboard.REL)
    git(root, "commit", "-q", "--allow-empty", "-m", "chore: dashboard state")
    seen = []

    def candidate_run(*_args, **_kwargs):
        seen.append(path.read_text(encoding="utf-8"))
        if outcome == "crashed":
            raise RuntimeError("injected")
        return {"status": "audit_refused"}

    monkeypatch.setattr(docs.candidate, "run", candidate_run)

    assert docs.main(["--project-root", str(root), "--stage", "--release", "v1.2.3"]) == 1

    assert seen and "Release: v1.2.3" in seen[0], capsys.readouterr().out  # it was written before the refusal
    assert path.is_file() is committed
    if committed:
        assert path.read_text(encoding="utf-8") == "the committed one" + chr(10)
    assert not git(root, "status", "--porcelain", "--", release_dashboard.REL).stdout.strip()


@pytest.mark.covers("FR-01.11/AC132")
def test_a_failed_restore_is_reported_and_the_step_still_ends_properly(tmp_path, monkeypatch, capsys):
    root = seed_repo(tmp_path / "repo")
    real_git, unpromoted = docs.git, []

    def failing_git(where, *args):
        if args[0] == "update-index":
            return subprocess.CompletedProcess(args, 128, "", "index.lock exists")
        return real_git(where, *args)

    monkeypatch.setattr(docs.audit_flow, "unpromote", lambda *a: unpromoted.append(a))
    original_write, original_unlink = Path.write_bytes, Path.unlink

    def refusing(original):
        def call(path, *args, **kwargs):
            if path.name == "build_dashboard.md":
                raise PermissionError("held open")
            return original(path, *args, **kwargs)
        return call

    def candidate_then_break(*_args, **_kwargs):
        monkeypatch.setattr(docs, "git", failing_git)
        monkeypatch.setattr(Path, "write_bytes", refusing(original_write))
        monkeypatch.setattr(Path, "unlink", refusing(original_unlink))
        return {"status": "audit_refused"}

    monkeypatch.setattr(docs.candidate, "run", candidate_then_break)

    assert docs.main(["--project-root", str(root), "--stage", "--release", "v1.2.3"]) == 1

    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "audit_refused" and unpromoted
    assert "index.lock exists" in out["dashboard_rewind_failed"] and "held open" in out["dashboard_rewind_failed"]
