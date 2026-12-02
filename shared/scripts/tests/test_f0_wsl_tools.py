"""Pins for the other parts of the WSL maintainer tool (scripts/f0_wsl_*.py): command translation, the report
path rewrite and --collect. The first two are pure and run everywhere; --collect runs its bash against a real
temporary git worktree and needs Linux bash and git (it is skipped elsewhere)."""
import importlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.covers("FR-01.11")  # the shared local test pool the WSL tool feeds
BS = "\\"


@pytest.fixture(scope="module")
def tool():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        mods = {n: importlib.import_module(n) for n in ("f0_wsl_cmd", "f0_wsl_results", "f0_wsl_collect", "f0_wsl_io")}
    finally:
        sys.path.remove(str(REPO / "scripts"))
    return mods


# ---------- translate_cmd ----------

def test_the_program_loses_its_windows_shim_and_backslashes(tool):
    out = tool["f0_wsl_cmd"].translate_cmd([f"node_modules{BS}.bin{BS}vitest.cmd", "run"], "C:/x", "/w")
    assert out == ["node_modules/.bin/vitest", "run"]
    assert tool["f0_wsl_cmd"].translate_cmd(["npm.cmd", "test"], "C:/x", "/w") == ["npm", "test"]
    assert tool["f0_wsl_cmd"].translate_cmd(["npx.exe", "x"], "C:/x", "/w")[0] == "npx"


def test_path_arguments_are_flipped_and_the_worktree_path_is_mapped(tool):
    win = f"C:{BS}dev{BS}repo{BS}.worktrees{BS}x"
    args = ["npm", f"client{BS}e2e{BS}x.spec.ts", f"--outputFile=C:{BS}dev{BS}repo{BS}.worktrees{BS}x{BS}out.json", "C:/dev/repo/.worktrees/x/o2.json"]
    out = tool["f0_wsl_cmd"].translate_cmd(args, win, "/home/u/wt")
    assert out[1] == "client/e2e/x.spec.ts"
    assert out[2] == "--outputFile=/home/u/wt/out.json"
    assert out[3] == "/home/u/wt/o2.json"


def test_regex_filters_and_sibling_repos_are_left_alone(tool):
    win = f"C:{BS}dev{BS}repo"
    args = ["npx", "vitest", "-t", f"foo{BS}.test", f"{BS}d+", "C:/dev/repo2/x", "c:/dev/repo/y", "a b" + BS + "c"]
    out = tool["f0_wsl_cmd"].translate_cmd(args, win, "/w")
    assert out[3] == f"foo{BS}.test" and out[4] == f"{BS}d+"
    assert out[5] == "C:/dev/repo2/x"  # a different repository that only shares the prefix
    assert out[6] == "/w/y"  # drive letter case does not matter
    assert out[7] == "a b" + BS + "c"  # contains a space: not a path


# ---------- rewrite_paths ----------

def _rw(tool, tmp_path, name, content, rel):
    repo, main = tmp_path / "wt", tmp_path / "main"
    repo.mkdir(exist_ok=True)
    main.mkdir(exist_ok=True)
    f = repo / rel
    f.write_bytes(content)
    problems = tool["f0_wsl_results"].rewrite_paths(main, repo, "/home/u", "leadwright", "r1", "abcd1234", [f"wt:{rel}"])
    return f, repo, problems


def test_report_paths_are_rewritten_keeping_line_endings_and_foreign_runs(tool, tmp_path):
    root = tool["f0_wsl_io"].ROOTDIR
    own = f"/home/u/{root}/leadwright-runs/r1-abcd1234"
    foreign = own + "-9999"  # a longer id that merely starts like ours
    f, repo, problems = _rw(tool, tmp_path, "leadwright", f'{{"a":"{own}/x.ts",\r\n"b":"{foreign}/y.ts"}}\r\n'.encode(), "out.json")
    text = f.read_bytes().decode()
    assert not problems
    assert "\r\n" in text
    assert str(repo).replace("\\", "/") + "/x.ts" in text
    assert foreign + "/y.ts" in text


def test_lcov_and_xml_reports_are_rewritten_and_other_files_are_not(tool, tmp_path):
    root = tool["f0_wsl_io"].ROOTDIR
    own = f"/home/u/{root}/leadwright-runs/r1-abcd1234"
    f, repo, _ = _rw(tool, tmp_path, "leadwright", f"SF:{own}/src/a.ts\n".encode(), "cov.info")
    assert str(repo).replace("\\", "/") + "/src/a.ts" in f.read_text(encoding="utf-8")
    g, _, _ = _rw(tool, tmp_path, "leadwright", f"{own}/bin\n".encode(), "notes.txt")
    assert own in g.read_text(encoding="utf-8")  # .txt is not a report format: left untouched


def test_a_non_utf8_report_is_reported_not_corrupted(tool, tmp_path):
    f, _, problems = _rw(tool, tmp_path, "leadwright", b"\xff\xfe\x00bad", "bad.json")
    assert problems and f.read_bytes() == b"\xff\xfe\x00bad"


# ---------- collect_back ----------

@pytest.mark.skipif(not (sys.platform.startswith("linux") and shutil.which("bash") and shutil.which("git")), reason="needs Linux bash and git")
def test_collect_copies_fresh_ignored_reports_and_nothing_else(tool, tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    base = home / tool["f0_wsl_io"].ROOTDIR
    run_id, token = "r1", "abcd1234"
    wt = base / "leadwright-runs" / f"{run_id}-{token}"
    wt.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=wt, check=True)
    (wt / "tracked.json").write_text("{}")
    subprocess.run(["git", "-c", "user.email=a@b", "-c", "user.name=t", "add", "."], cwd=wt, check=True)
    subprocess.run(["git", "-c", "user.email=a@b", "-c", "user.name=t", "commit", "-qm", "x"], cwd=wt, check=True)
    marker = base / "markers" / f"{run_id}-{token}"
    marker.parent.mkdir(parents=True)
    marker.write_text("")
    past = time.time() - 100
    os.utime(marker, (past, past))
    (wt / "out").mkdir()
    (wt / "out" / "vitest.json").write_text('{"ok":1}')  # fresh, not tracked
    (wt / "tracked.json").write_text('{"changed":1}')  # fresh but tracked: must never be copied over
    (wt / "node_modules" / "p").mkdir(parents=True)
    (wt / "node_modules" / "p" / "r.json").write_text("{}")
    dst = tmp_path / "win"
    dst.mkdir()
    collect = sys.modules["f0_wsl_collect"]

    def local_bash(script, **_):
        r = subprocess.run(["bash", "-s"], input=script.encode(), capture_output=True, env={**os.environ, "HOME": str(home)})
        return subprocess.CompletedProcess(r.args, r.returncode, r.stdout.decode(), r.stderr.decode())

    monkeypatch.setattr(collect, "wsl", local_bash)
    monkeypatch.setattr(collect, "wpath", lambda p: str(p))
    moved, errors = collect.collect_back("leadwright", run_id, token, dst, ["out/*.json", "**/*.json"])
    assert errors == []
    assert moved.count("wt:out/vitest.json") >= 1
    assert (dst / "out" / "vitest.json").read_text() == '{"ok":1}'
    assert not (dst / "tracked.json").exists() and not (dst / "node_modules").exists()
    _, errors = collect.collect_back("leadwright", run_id, token, dst, ["out/missing-*.json"])
    assert errors and "matched no file" in errors[0]


def test_collect_patterns_are_validated(tool):
    ok = tool["f0_wsl_collect"].valid_pattern
    assert ok("out/*.json") and ok("coverage/lcov.info")
    assert not ok("../etc/passwd") and not ok("/abs/path") and not ok("a b") and not ok("x;rm")
