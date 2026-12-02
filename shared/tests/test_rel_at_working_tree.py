"""R1e-3 (BRIEF 16): ``rel_at(commit=None)`` follows the on-disk rule of ``path()``, and no production code names a
moved file in a ``git show <rev>:<name>`` literal.

The working-tree answer used to prefer the new place without the two-copies check, so a CI step could read one
copy while the gate beside it refused both. Now two copies raise (a fix text), and the CLI exits 3 (fail closed,
like an unreadable commit). The literal guard keeps every historical read going through ``rel_at``.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "shared" / "scripts"))
sys.path.insert(0, str(REPO / "shared" / "testkit"))

import layout_states as ls  # noqa: E402
from lib import shipwright_paths as sp  # noqa: E402
from tools import shipwright_rel_at  # noqa: E402


@pytest.mark.covers("FR-01.11")
def test_the_working_tree_answer_matches_path_for_every_healthy_state(tmp_path):
    root = tmp_path / "p"
    root.mkdir()
    assert sp.rel_at("bloat_baseline", None, root) == sp.legacy_rel("bloat_baseline")   # neither exists: the root name
    (root / sp.legacy_rel("bloat_baseline")).write_text("{}", encoding="utf-8")
    assert sp.rel_at("bloat_baseline", None, root) == sp.legacy_rel("bloat_baseline")
    (root / sp.legacy_rel("bloat_baseline")).unlink()
    (root / sp.new_rel("bloat_baseline")).parent.mkdir(parents=True)
    (root / sp.new_rel("bloat_baseline")).write_text("{}", encoding="utf-8")
    assert sp.rel_at("bloat_baseline", None, root) == sp.new_rel("bloat_baseline")
    assert sp.rel_at("events", None, root) == sp.legacy_rel("events")   # a file that never moves
    assert sp.rel_at("bloat_baseline", None, str(root)) == sp.new_rel("bloat_baseline")   # a str root too


@pytest.mark.covers("FR-01.11")
def test_two_copies_in_the_working_tree_raise_and_the_cli_fails_closed(tmp_path, capsys):
    root = ls.two_copies(tmp_path / "p", "bloat_baseline")
    with pytest.raises(Exception) as caught:   # matched by code: each tree holds its own LayoutError class
        sp.rel_at("bloat_baseline", None, root)
    assert caught.value.code == "both_copies"
    assert shipwright_rel_at.main(["bloat_baseline", "--project-root", str(root)]) == 3
    err = capsys.readouterr().err
    assert "both_copies" in err and "Traceback" not in err


@pytest.mark.covers("FR-01.11")
def test_an_unfinished_move_in_the_working_tree_raises_too(tmp_path, capsys):
    root = tmp_path / "p"
    root.mkdir()
    ls.unfinished_move(root)
    with pytest.raises(Exception) as caught:
        sp.rel_at("run_config", None, root)
    assert caught.value.code == "incomplete_migration"
    assert shipwright_rel_at.main(["run_config", "--project-root", str(root)]) == 3
    assert "incomplete_migration" in capsys.readouterr().err


@pytest.mark.covers("FR-01.11")
def test_the_cli_still_answers_a_healthy_working_tree(tmp_path, capsysbinary):
    root = tmp_path / "p"
    root.mkdir()
    assert shipwright_rel_at.main(["bloat_baseline", "--project-root", str(root)]) == 0
    assert capsysbinary.readouterr().out == (sp.legacy_rel("bloat_baseline") + "\n").encode()


_LITERAL = re.compile(r"(?:(?:git\s+(?:show|cat-file)[^\n]*|ls-tree[^\n]*|[\w${}.^~/@-]+)"
                      r":shipwright_[a-z_]+\.(?:json|yaml|yml)|ls-tree[^\n]*shipwright_[a-z_]+\.(?:json|yaml|yml))", re.I)
_SKIP = {"tests", "__pycache__", "node_modules", ".venv"}


@pytest.mark.covers("FR-01.11")
def test_no_production_code_reads_a_moved_file_at_a_commit_by_its_root_name():
    """``<rev>:shipwright_x.json`` reads the stub (or nothing) after R3; ``rel_at`` answers the place at that
    commit. Scans ``shared/``, ``plugins/``, ``scripts/``, ``integration-tests/`` and ``.github/`` (BRIEF 14.4 / 16).
    The git hook ``scripts/hooks/pre-commit`` has no suffix and holds no such read; SKILL.md snippets are prose."""
    hits = []
    for base, suffixes in ((REPO / "shared", {".py", ".sh"}), (REPO / "plugins", {".py", ".sh"}),
                           (REPO / "scripts", {".py", ".sh"}), (REPO / "integration-tests", {".py", ".sh"}),
                           (REPO / ".github", {".yml", ".yaml", ".sh"})):
        for path in base.rglob("*"):
            if path.suffix not in suffixes or _SKIP & set(path.relative_to(REPO).parts) or not path.is_file():
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if _LITERAL.search(line):
                    hits.append(f"{path.relative_to(REPO).as_posix()}:{number}: {line.strip()[:100]}")
    assert hits == [], "read it through shipwright_paths.rel_at(key, commit, root):\n" + "\n".join(hits)


@pytest.mark.covers("FR-01.11")
def test_the_literal_guard_matches_what_it_is_for():
    for bad in ('git show HEAD:shipwright_run_config.json', 'f"{sha}:shipwright_test_results.json"',
                "['git', 'show', 'HEAD:shipwright_x.json']", "origin/main:shipwright_x.json", "HEAD~1:shipwright_x.json",
                "${{ github.sha }}:shipwright_x.json", "$BASE:shipwright_x.yml", "git ls-tree HEAD -- shipwright_x.json",
                "run(['git', 'show', 'abc:shipwright_bloat_baseline.json'])", "git cat-file -p $X:shipwright_a.yaml"):
        assert _LITERAL.search(bad), bad
    for fine in ("shipwright_run_config.json", "path('x') / 'shipwright_a.json'", "rel_at('a', sha, root)"):
        assert not _LITERAL.search(fine), fine
