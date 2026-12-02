"""R1e-3 (BRIEF 12.e, 16): the bloat anti-ratchet reads the baseline a commit would carry, and says a faulty layout.

``--staged`` read the baseline from the working tree, so a staged deletion with the file still on disk passed;
now the INDEX answers. Two copies of the baseline (or an unfinished move) were a bare traceback; now they are
the fix text and exit 1 (fail closed, like a malformed baseline). In-process: the script is imported by path.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "shared" / "testkit"))

import layout_states as ls  # noqa: E402

sys.path.insert(0, str(REPO / "shared" / "scripts"))

_SCRIPT = REPO / "shared" / "scripts" / "hooks" / "anti_ratchet_check.py"
_NEW = ".shipwright/config/shipwright_bloat_baseline.json"
_OLD = "shipwright_bloat_baseline.json"
_DOC = {"version": 1, "entries": [{"path": "a.py", "limit": 300, "current": 310, "state": "grandfathered", "adr": None}]}


@pytest.fixture(scope="module")
def check():
    name = "_anti_ratchet_check_under_test"
    spec = importlib.util.spec_from_file_location(name, _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # registered before exec: a module that reaches itself by name finds it
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.email=t@example.com", "-c", "user.name=T", *args], cwd=repo,
                          check=True, capture_output=True, text=True).stdout


def _repo(tmp_path: Path, lines: int = 310) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    (repo / "a.py").write_text("\n".join(f"l{i}" for i in range(lines)) + "\n")
    _git(repo, "add", "a.py")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def _put(repo: Path, rel: str, doc: dict | str = _DOC, *, stage: bool = True) -> None:
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc if isinstance(doc, str) else json.dumps(doc), encoding="utf-8")
    if stage:
        _git(repo, "add", rel)


def _run(check, repo: Path, capsys, *extra: str) -> tuple[int, str]:
    code = check.main(["--project-root", str(repo), *extra])
    return code, capsys.readouterr().err


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("rel", [_OLD, _NEW])
def test_a_staged_deletion_with_the_file_still_on_disk_blocks(check, tmp_path, capsys, rel):
    repo = _repo(tmp_path)
    _put(repo, rel)
    _git(repo, "commit", "-q", "-m", "baseline")
    _git(repo, "rm", "-q", "--cached", rel)  # staged deletion, the working-tree copy stays
    assert (repo / rel).is_file()
    code, err = _run(check, repo, capsys, "--staged", "--require-baseline")
    assert code == 1 and "no baseline in the index" in err and "failing closed" in err


@pytest.mark.covers("FR-01.11")
def test_the_index_baseline_decides_not_an_edited_working_tree_copy(check, tmp_path, capsys):
    """A baseline raised on disk but not staged does not excuse a staged ratchet: the commit would carry the old one."""
    repo = _repo(tmp_path)
    _put(repo, _OLD)
    (repo / "a.py").write_text("\n".join(f"l{i}" for i in range(500)) + "\n")
    _git(repo, "add", "a.py")
    _put(repo, _OLD, {**_DOC, "entries": [{**_DOC["entries"][0], "current": 600}]}, stage=False)
    code, _ = _run(check, repo, capsys, "--staged", "--require-baseline")
    assert code == 1
    _git(repo, "add", _OLD)  # staging the raised baseline is what lets the commit through
    assert _run(check, repo, capsys, "--staged", "--require-baseline")[0] == 0


@pytest.mark.covers("FR-01.11")
def test_a_baseline_staged_in_both_places_or_malformed_fails_closed(check, tmp_path, capsys):
    repo = _repo(tmp_path)
    _put(repo, _OLD)
    _put(repo, _NEW)
    assert _ar_state(repo) == "both"
    code, err = _run(check, repo, capsys, "--staged")   # the disk check names it first; either way it fails closed
    assert code == 1 and "both_copies" in err
    _git(repo, "rm", "-q", "-f", _NEW)
    _put(repo, _OLD, "{not json")
    code, err = _run(check, repo, capsys, "--staged", "--json")
    assert code == 1 and "malformed" in err
    _put(repo, _OLD, json.dumps({"version": 1, "entries": "x"}))
    assert _run(check, repo, capsys, "--staged")[0] == 1


@pytest.mark.covers("FR-01.11")
def test_without_require_baseline_an_absent_index_copy_reads_the_working_tree_as_before(check, tmp_path, capsys):
    """Proved by a ratchet only the WORKING-TREE baseline can catch (the index holds none)."""
    repo = _repo(tmp_path)
    (repo / "a.py").write_text("\n".join(f"l{i}" for i in range(500)) + "\n")
    _git(repo, "add", "a.py")
    _put(repo, _OLD, stage=False)
    assert _run(check, repo, capsys, "--staged")[0] == 1
    assert _run(check, repo, capsys, "--staged", "--require-baseline")[0] == 1
    assert "no baseline in the index" in _run(check, repo, capsys, "--staged", "--require-baseline")[1]


@pytest.mark.covers("FR-01.11")
def test_git_failing_is_fail_open_only_without_require_baseline(check, tmp_path, capsys):
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / _OLD).write_text(json.dumps(_DOC), encoding="utf-8")
    assert _ar_state(plain) == "git"
    assert _run(check, plain, capsys, "--staged")[0] == 0   # the old behaviour: the working tree answers
    code, err = _run(check, plain, capsys, "--staged", "--require-baseline")
    assert code == 1 and "git could not read the index" in err


def _ar_state(root: Path) -> str:
    from lib import anti_ratchet
    return anti_ratchet.load_staged_baseline(root)[1]


@pytest.mark.covers("FR-01.11")
def test_a_conflicted_baseline_fails_closed(check, tmp_path, capsys):
    repo = _repo(tmp_path)
    blobs = [subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=repo, input=json.dumps({**_DOC, "version": n}),
                            capture_output=True, text=True, check=True).stdout.strip() for n in (1, 2, 3)]
    rows = "".join(f"100644 {sha} {stage}\t{_OLD}\n" for stage, sha in enumerate(blobs, 1))   # stages 1-3: a conflict
    subprocess.run(["git", "update-index", "--index-info"], cwd=repo, input=rows.encode(), check=True)
    (repo / _OLD).write_text("<<<<<<< conflict", encoding="utf-8")
    assert _ar_state(repo) == "unmerged"
    code, err = _run(check, repo, capsys, "--staged")
    assert code == 1 and "merge conflict" in err


@pytest.mark.covers("FR-01.11")
def test_a_bom_baseline_and_a_sub_directory_root_are_read(tmp_path):
    repo = _repo(tmp_path)
    sub = repo / "proj"
    _put(repo, "proj/" + _OLD, "\ufeff" + json.dumps(_DOC))   # PowerShell writes a BOM
    assert _ar_state(sub) == "ok"


@pytest.mark.covers("FR-01.11")
def test_a_valid_staged_copy_does_not_hide_a_second_copy_on_disk(check, tmp_path, capsys):
    repo = _repo(tmp_path)
    _put(repo, _OLD)                       # staged, valid
    _put(repo, _NEW, stage=False)          # a second copy, only on disk
    code = check.main(["--project-root", str(repo), "--staged", "--require-baseline", "--json"])
    captured = capsys.readouterr()
    assert code == 1 and json.loads(captured.out)["reason"] == "layout-error"


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("mode", ["--staged", "--worktree"])
def test_two_copies_on_disk_are_a_fix_text_not_a_traceback(check, tmp_path, capsys, mode):
    repo = _repo(tmp_path)
    ls.two_copies(repo, "bloat_baseline", json.dumps(_DOC))
    code = check.main(["--project-root", str(repo), mode, "--json"])
    captured = capsys.readouterr()
    assert code == 1 and "both_copies" in captured.err and "failing closed" in captured.err
    assert json.loads(captured.out)["reason"] == "layout-error"
