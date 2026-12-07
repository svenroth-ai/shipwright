"""Tests for ``shared/scripts/tools/check_agent_doc_shape.py``.

Covers both modes: full-corpus (every waiting note and every list line dated
after the lists closed) and forward-only (git base diff, the path the F11
verifier reuses), the no-git no-op, and the ``main()`` CLI surfaces.
"""

from __future__ import annotations

import pytest
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SHARED_SCRIPTS = _REPO_ROOT / "shared" / "scripts"
for _p in (str(_SHARED_SCRIPTS), str(_SHARED_SCRIPTS / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tools.check_agent_doc_shape import find_violations, main  # noqa: E402
from test_hygiene import skip_or_fail_on_missing_binary  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")

_GIT_HINT = "git not on PATH — CI provisions it via actions/checkout"

_CANON = "- **iterate-2026-07-01-x** (2026-07-01): Component — a real thing. → decision_log (Run-ID)"
_NONCANON = "- **Campaign X** (2026-07-01): a thing. → decision_log (Run-ID)"


def _write_docs(project_root: Path, arch_updates: str = "") -> None:
    doc = project_root / ".shipwright" / "agent_docs"
    doc.mkdir(parents=True, exist_ok=True)
    (doc / "architecture.md").write_text(
        f"# Architecture\n\n## Architecture Updates\n{arch_updates}", encoding="utf-8"
    )
    (doc / "conventions.md").write_text(
        "# Conventions\n\n## Convention Updates\n\n## Learnings\n", encoding="utf-8"
    )


def _note(project_root: Path, text: str) -> None:
    folder = project_root / ".shipwright" / "agent_docs" / "decision-drops" / "bullets"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "architecture--k--aaaaaaaa--bbbbbbbb.md").write_text(text + "\n", encoding="utf-8")


# --- full-corpus mode (no git needed) ---------------------------------------


def test_full_corpus_flags_a_noncanonical_note(tmp_path: Path):
    _write_docs(tmp_path)
    _note(tmp_path, _NONCANON)
    violations, base = find_violations(tmp_path, full_corpus=True)
    assert base is None
    assert [header for _f, header, _m in violations] == ["## Architecture Updates"]


def test_full_corpus_clean_when_compliant(tmp_path: Path):
    _write_docs(tmp_path)
    _note(tmp_path, _CANON)
    assert find_violations(tmp_path, full_corpus=True)[0] == []


def test_full_corpus_refuses_a_list_line_dated_after_the_lists_closed(tmp_path: Path):
    _write_docs(tmp_path, arch_updates=f"{_CANON.replace('2026-07-01', '2027-01-02')}\n")
    violations, _ = find_violations(tmp_path, full_corpus=True)
    assert len(violations) == 1 and "write_doc_bullet.py" in violations[0][2]


# --- forward-only mode (git base) -------------------------------------------


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)


def _base_repo(tmp_path: Path, arch_updates: str) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    _write_docs(repo, arch_updates=arch_updates)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def test_forward_only_flags_only_new_noncanonical(tmp_path: Path):
    skip_or_fail_on_missing_binary("git", _GIT_HINT)
    repo = _base_repo(tmp_path, arch_updates="")  # clean base
    arch = repo / ".shipwright" / "agent_docs" / "architecture.md"
    arch.write_text(arch.read_text(encoding="utf-8") + f"{_NONCANON}\n", encoding="utf-8")
    violations, resolved = find_violations(repo)
    assert resolved is not None
    assert len(violations) == 1 and "Architecture Updates" in violations[0][1]


def test_forward_only_ignores_untouched_legacy_noncanonical(tmp_path: Path):
    skip_or_fail_on_missing_binary("git", _GIT_HINT)
    repo = _base_repo(tmp_path, arch_updates=f"{_NONCANON}\n")  # legacy junk in base
    violations, _ = find_violations(repo)
    assert violations == []


def test_forward_only_no_git_is_noop(tmp_path: Path):
    _write_docs(tmp_path, arch_updates=f"{_NONCANON}\n")
    violations, base = find_violations(tmp_path)
    assert base is None and violations == []


# --- main() CLI surfaces -----------------------------------------------------


@pytest.mark.covers("FR-01.11")
def test_cli_all_flags_and_exits_1(tmp_path: Path, monkeypatch, capsys):
    _write_docs(tmp_path)
    _note(tmp_path, _NONCANON)
    monkeypatch.setattr(
        sys, "argv", ["check_agent_doc_shape.py", "--project-root", str(tmp_path), "--all"]
    )
    assert main() == 1
    assert "refused entry" in capsys.readouterr().out


def test_cli_all_clean_exits_0(tmp_path: Path, monkeypatch, capsys):
    _write_docs(tmp_path, arch_updates=f"{_CANON}\n")
    monkeypatch.setattr(
        sys, "argv", ["check_agent_doc_shape.py", "--project-root", str(tmp_path), "--all"]
    )
    assert main() == 0
    assert "OK" in capsys.readouterr().out


def test_cli_no_git_base_skips(tmp_path: Path, monkeypatch, capsys):
    _write_docs(tmp_path, arch_updates=f"{_NONCANON}\n")
    monkeypatch.setattr(
        sys, "argv", ["check_agent_doc_shape.py", "--project-root", str(tmp_path)]
    )
    assert main() == 0
    assert "no git base resolvable" in capsys.readouterr().out


@pytest.mark.covers("FR-01.11/AC117")
def test_forward_only_refuses_a_removed_list_that_a_stale_branch_brings_back(tmp_path: Path):
    skip_or_fail_on_missing_binary("git", _GIT_HINT)
    repo = _base_repo(tmp_path, arch_updates="")
    arch = repo / ".shipwright" / "agent_docs" / "architecture.md"
    arch.write_text("# Architecture\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "list removed")
    arch.write_text(f"# Architecture\n\n## Architecture Updates\n\n{_CANON}\n", encoding="utf-8")
    violations, _ = find_violations(repo)
    assert len(violations) == 1 and "write_doc_bullet.py" in violations[0][2]


@pytest.mark.covers("FR-01.11/AC117")
def test_forward_only_refuses_a_second_entry_under_an_existing_anchor(tmp_path: Path):
    skip_or_fail_on_missing_binary("git", _GIT_HINT)
    repo = _base_repo(tmp_path, arch_updates=f"{_CANON}\n")
    arch = repo / ".shipwright" / "agent_docs" / "architecture.md"
    arch.write_text(arch.read_text(encoding="utf-8") + f"{_CANON.replace('a real', 'another')}\n", encoding="utf-8")
    violations, _ = find_violations(repo)
    assert len(violations) == 1 and "write_doc_bullet.py" in violations[0][2]
