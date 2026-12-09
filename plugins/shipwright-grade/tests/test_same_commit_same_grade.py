"""A folder and a fresh clone of one commit are graded the same (FR-01.18/AC02, finding F-07).

Only what the commit holds is graded and both read the same history. What stays with the machine
(installed packages, a shallow copy, a commit that cannot be set up on its own) is said in the report."""

from __future__ import annotations

import html
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

import snapshot
from clone import _run_clone
from conftest import _API_PY, _base_env, _git, build_repo, require_git
from git_exec import run_git
from grade import run
from repo_context import Caps
from synthetic_projection import collect_events
from test_authoritative import _canonical_repo

pytestmark = pytest.mark.covers("FR-01.18/AC02")

_FORMATS = ["terminal", "markdown", "json", "html"]
# one dependency per line: the shared collector does not read a one-line list
_DEPENDENCIES = '[project]\nname = "p"\ndependencies = [\n    "fastapi",\n]\n'
_COMMITTED = "Only what the commit holds was graded"
_LICENCES = "licences can come from the packages installed on this machine"
_PARTIAL = "holds only part of the history"
_FOLDER = "the files of this folder were graded as they lie"


def _out(capsys, target: Path, fmt: str = "json") -> str:
    assert run([str(target), "--format", fmt]) == 0
    return html.unescape(capsys.readouterr().out)


def _report(capsys, target: Path) -> dict:
    return json.loads(_out(capsys, target))


def _dimension(report: dict, key: str) -> dict:
    return next(d for d in report["dimensions"] if d["key"] == key)


def _fresh_clone(source: Path, parent: Path) -> Path:
    parent.mkdir(parents=True)
    _git(["clone", "-q", str(source), str(parent / source.name)], parent)
    return parent / source.name


def _copy(source: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(source, tmp_path / "work" / "project"))


def _install(root: Path, name: str, licence: str) -> None:
    for site in (root / ".venv/Lib/site-packages", root / ".venv/lib/python3.11/site-packages"):
        info = site / f"{name}-1.0.dist-info"
        info.mkdir(parents=True)
        (info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\nLicense: {licence}\n", encoding="utf-8")


def _many_merges(root: Path, rounds: int) -> Path:
    """``rounds`` side branches, each merged: more steps back than ordinary commits."""
    require_git()
    root.mkdir()
    _git(["init", "-q", "-b", "main"], root)
    stream, mark, tip = [], 0, 0
    def commit(ref: str, subject: str, parents: list[int]) -> int:
        nonlocal mark
        mark += 1
        stream.append(f"commit refs/heads/{ref}\nmark :{mark}\n"
                      f"committer T <t@example.invalid> {1_700_000_000 + mark} +0000\n"
                      f"data {len(subject)}\n{subject}\n")
        stream.extend(f"{'from' if i == 0 else 'merge'} :{p}\n" for i, p in enumerate(parents))
        return mark
    tip = commit("main", "feat: start", [])
    for number in range(rounds):
        side = commit("side", f"feat: work {number}", [tip])
        tip = commit("main", f"merge {number}", [tip, side])
    subprocess.run(["git", "fast-import", "--quiet"], cwd=root, input="".join(stream).encode(),
                   check=True, capture_output=True, env=_base_env())
    _git(["config", "uploadpack.allowFilter", "true"], root)
    return root


def test_a_fetched_copy_reads_the_same_history_as_the_folder_it_was_fetched_from(tmp_path: Path):
    source = _many_merges(tmp_path / "merges", Caps().max_commits + 20)
    dest = tmp_path / "fetched"
    _run_clone(source.as_uri(), dest, allow_local=True)
    window = [e.sha for e in collect_events(source, max_commits=Caps().max_commits)]
    assert len(window) == Caps().max_commits
    assert [e.sha for e in collect_events(dest, max_commits=Caps().max_commits)] == window


def test_reading_a_fetched_copy_never_fetches_an_old_tree(tmp_path: Path):
    source = build_repo(tmp_path / "source", [
        {"subject": "feat: a", "files": {"a.py": "x = 1\n"}},
        {"subject": "feat: b", "files": {"a.py": "x = 2\n"}}])
    _git(["config", "uploadpack.allowFilter", "true"], source)
    _run_clone(source.as_uri(), tmp_path / "copy", allow_local=True)
    first = subprocess.run(["git", "-C", str(source), "rev-list", "--max-parents=0", "HEAD"],
                           check=True, capture_output=True, text=True).stdout.strip()
    assert run_git(["cat-file", "-p", first], tmp_path / "copy")[0] == 0
    assert run_git(["ls-tree", first], tmp_path / "copy")[0] != 0


def test_a_dirty_lockfile_does_not_count(tmp_path: Path, capsys):
    lock = {"lockfileVersion": 3, "packages": {"node_modules/left": {"version": "1.0.0", "license": "MIT"}}}
    work = build_repo(tmp_path / "work" / "project", [{"subject": "feat: a", "files": {
        "a.js": "x = 1\n", "package.json": json.dumps({"dependencies": {"left": "^1", "right": "^2"}}),
        "package-lock.json": json.dumps(lock)}}])
    before = _report(capsys, work)
    lock["packages"]["node_modules/left"]["license"] = "GPL-3.0"
    lock["packages"]["node_modules/right"] = {"version": "2.0.0", "license": "GPL-3.0"}
    (work / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")
    assert _report(capsys, work) == before


def test_an_installed_package_completes_what_the_lockfile_leaves_open(tmp_path: Path, capsys):
    work = build_repo(tmp_path / "work" / "project", [{"subject": "feat: a", "files": {
        "a.js": "x = 1\n", "web/package.json": json.dumps({"dependencies": {"left": "^1"}}),
        ".gitignore": "node_modules/\n"}}])
    installed = work / "web" / "node_modules" / "left"
    installed.mkdir(parents=True)
    (installed / "package.json").write_text('{"version": "1.2.0", "license": "GPL-3.0"}', encoding="utf-8")
    assert "1 copyleft" in _dimension(_report(capsys, work), "dependency_hygiene")["detail"]


def test_a_folder_the_commit_does_not_hold_is_graded_as_it_lies(well_run_repo: Path, tmp_path: Path, capsys):
    new = _copy(well_run_repo, tmp_path) / "not_committed"
    new.mkdir()
    (new / "app.py").write_text("x = 1\n", encoding="utf-8")
    report = _report(capsys, new)
    assert _FOLDER in report["honest_ceiling_note"]
    assert _dimension(report, "maintainability")["score"] is not None


def test_uncommitted_and_untracked_files_do_not_count(well_run_repo: Path, tmp_path: Path, capsys):
    work = _copy(well_run_repo, tmp_path)
    clone = _fresh_clone(work, tmp_path / "elsewhere")
    (work / "app" / "api.py").write_text(_API_PY + "# long\n" * 400, encoding="utf-8")
    (work / "app" / "huge.py").write_text("x = 1\n" * 900, encoding="utf-8")
    (work / "tests" / "test_api.py").unlink()
    (work / ".github" / "workflows" / "ci.yml").unlink()
    (work / "extra").mkdir()
    (work / "extra" / "pyproject.toml").write_text(_DEPENDENCIES, encoding="utf-8")
    _install(work, "fastapi", "MIT")
    assert _report(capsys, work) == _report(capsys, clone)


@pytest.mark.parametrize("fmt", _FORMATS)
def test_installed_packages_are_named_as_staying_with_the_machine(tmp_path: Path, capsys, fmt):
    work = build_repo(tmp_path / "work" / "project", [
        {"subject": "feat: a", "files": {"a.py": "x = 1\n", "pyproject.toml": _DEPENDENCIES}}])
    clone = _fresh_clone(work, tmp_path / "elsewhere")
    _install(work, "fastapi", "MIT")
    for target in (work, clone):
        out = _out(capsys, target, fmt)
        assert _LICENCES in out and _COMMITTED in out
    # the scoring is unchanged: the licence found here still counts here and not in the clone
    assert _dimension(_report(capsys, work), "dependency_hygiene")["score"] is not None
    assert _dimension(_report(capsys, clone), "dependency_hygiene")["score"] is None


def test_a_declaration_removed_without_a_commit_keeps_its_installed_licence(tmp_path: Path, capsys):
    work = build_repo(tmp_path / "work" / "project", [
        {"subject": "feat: a", "files": {"a.py": "x = 1\n", "pyproject.toml": _DEPENDENCIES}}])
    _install(work, "fastapi", "MIT")
    before = _report(capsys, work)
    (work / "pyproject.toml").write_text('[project]\nname = "p"\n', encoding="utf-8")
    assert _report(capsys, work) == before
    assert _dimension(before, "dependency_hygiene")["score"] is not None


def test_an_untracked_product_intent_is_not_the_commits_intent(well_run_repo: Path, tmp_path: Path, capsys):
    work = _copy(well_run_repo, tmp_path)
    assert run([str(work), "--format", "markdown"]) == 0
    clean = capsys.readouterr().out
    intent = work / ".shipwright" / "planning" / "intent.md"
    intent.parent.mkdir(parents=True, exist_ok=True)
    intent.write_text("# Intent\n", encoding="utf-8")
    assert run([str(work), "--format", "markdown"]) == 0
    assert capsys.readouterr().out == clean
    assert "declares no product intent" in clean


def test_a_repository_without_a_commit_is_graded_as_it_lies(tmp_path: Path, capsys):
    work = tmp_path / "unborn"
    work.mkdir()
    _git(["init", "-q"], work)
    (work / "app.py").write_text("x = 1\n", encoding="utf-8")
    report = _report(capsys, work)
    assert _FOLDER in report["honest_ceiling_note"]
    assert _dimension(report, "maintainability")["score"] is not None


def test_a_project_without_dependencies_says_nothing_about_licences(tmp_path: Path, capsys):
    repo = build_repo(tmp_path / "plain", [{"subject": "feat: a", "files": {"a.py": "x = 1\n"}}])
    out = _out(capsys, repo)
    assert _COMMITTED in out and _LICENCES not in out


def test_a_grade_from_records_reads_the_commit_and_the_installed_packages(tmp_path: Path, capsys):
    source = _canonical_repo(tmp_path / "records")
    (source / "pyproject.toml").write_text(_DEPENDENCIES, encoding="utf-8")
    _git(["add", "pyproject.toml"], source)
    _git(["commit", "-q", "--no-gpg-sign", "-m", "chore: deps"], source)
    clone = _fresh_clone(source, tmp_path / "elsewhere")
    bare_report = _report(capsys, source)
    (source / "shipwright_events.jsonl").write_text("not json\n", encoding="utf-8")
    assert _report(capsys, source) == bare_report == _report(capsys, clone)
    assert bare_report["mode"] == "authoritative" and _LICENCES in bare_report["honest_ceiling_note"]
    _install(source, "fastapi", "MIT")
    installed = _report(capsys, source)
    assert _dimension(installed, "dependency_hygiene") != _dimension(bare_report, "dependency_hygiene")


def test_a_shallow_copy_says_so(shallow_repo: Path, capsys):
    assert _PARTIAL in _report(capsys, shallow_repo)["honest_ceiling_note"]


def test_a_commit_that_cannot_be_set_up_grades_the_folder_and_says_so(
    well_run_repo: Path, capsys, monkeypatch
):
    monkeypatch.setattr(snapshot, "_materialise", lambda source, tmp: None)
    note = _report(capsys, well_run_repo)["honest_ceiling_note"]
    assert _FOLDER in note and _COMMITTED not in note


def test_a_commit_whose_files_are_gone_is_not_read_as_an_empty_one(
    well_run_repo: Path, tmp_path: Path, capsys
):
    work = _copy(well_run_repo, tmp_path)
    head = subprocess.run(["git", "-C", str(work), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()
    lost = work / ".git" / "objects" / head[:2] / head[2:]
    lost.chmod(0o600)
    lost.unlink()
    report = _report(capsys, work)
    assert _FOLDER in report["honest_ceiling_note"]
    assert _dimension(report, "maintainability")["score"] is not None


def test_a_link_in_the_commit_cannot_move_the_copy_outside(tmp_path: Path):
    repo = build_repo(tmp_path / "linked", [{"subject": "feat: a", "files": {"a.py": "x = 1\n"}}])
    outside = tmp_path / "outside"
    outside.mkdir()
    blob = subprocess.run(["git", "-C", str(repo), "hash-object", "-w", "--stdin"], check=True,
                          input=str(outside).encode(), capture_output=True).stdout.decode().strip()
    _git(["update-index", "--add", "--cacheinfo", f"120000,{blob},sub"], repo)
    _git(["commit", "-q", "--no-gpg-sign", "-m", "chore: link"], repo)
    (repo / "sub" / "deeper").mkdir(parents=True)  # a real directory in the folder
    with snapshot.committed_copy(repo / "sub" / "deeper") as copy:
        assert copy is None or copy.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
    assert list(outside.iterdir()) == []


def test_a_filter_the_user_configured_does_not_run_on_the_graded_files(tmp_path: Path, monkeypatch):
    repo = build_repo(tmp_path / "filtered", [{"subject": "feat: a", "files": {
        ".gitattributes": "*.py filter=mark\n", "a.py": "x = 1\n"}}])
    ran, config = tmp_path / "ran", tmp_path / "user.gitconfig"
    config.write_text(f'[filter "mark"]\n\tsmudge = touch "{ran.as_posix()}"; cat\n', encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    with snapshot.committed_copy(repo) as copy:
        assert copy is not None and (copy / "a.py").is_file()
    assert not ran.exists()


def test_a_bare_repository_is_graded_like_a_fresh_clone_of_it(well_run_repo: Path, tmp_path: Path, capsys):
    clone = _fresh_clone(well_run_repo, tmp_path / "clone")
    bare = tmp_path / "bare" / clone.name
    _git(["clone", "-q", "--bare", str(well_run_repo), str(bare)], tmp_path)
    assert _report(capsys, bare) == _report(capsys, clone)


def test_a_folder_inside_a_repository_is_still_graded_as_that_folder(
    well_run_repo: Path, tmp_path: Path, capsys
):
    work = _copy(well_run_repo, tmp_path)
    (work / "app" / "untracked.py").write_text("x = 1\n" * 900, encoding="utf-8")
    report = _report(capsys, work / "app")
    assert report["target_display"] == "app"
    assert _dimension(report, "maintainability")["detail"].startswith("0/1 ")


def test_a_git_environment_pointing_at_the_repository_does_not_reach_it(
    well_run_repo: Path, tmp_path: Path, capsys, monkeypatch
):
    work = _copy(well_run_repo, tmp_path)
    before = {p: p.read_bytes() for p in (work / ".git").rglob("*") if p.is_file()}
    monkeypatch.setenv("GIT_DIR", str(work / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(work))
    assert _report(capsys, work)["grade"]
    assert {p: p.read_bytes() for p in (work / ".git").rglob("*") if p.is_file()} == before
