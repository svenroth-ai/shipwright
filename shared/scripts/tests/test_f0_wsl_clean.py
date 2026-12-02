"""The WSL reaper (scripts/f0_wsl_clean.py REAP_FN) deletes directories, so its keep/remove rules are pinned here.

The bash function runs for real against a temporary HOME. It needs bash, flock and /proc, so the tests skip on
hosts without them (plain Windows); F0 in WSL and the Linux CI groups run them.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
pytestmark = [
    pytest.mark.skipif(
        not (sys.platform.startswith("linux") and shutil.which("bash") and shutil.which("flock")),
        reason="needs Linux bash, flock and /proc",
    ),
    pytest.mark.covers("FR-01.11"),  # the shared local test pool the WSL tool feeds
]


def _load():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        spec = importlib.util.spec_from_file_location("f0_wsl_clean_under_test", REPO / "scripts" / "f0_wsl_clean.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod  # register before exec
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(REPO / "scripts"))


ID = "run-abcd1234"
REPO_NAME = "leadwright"


@pytest.fixture
def box(tmp_path):
    base = tmp_path / ".shipwright-f0"
    wt = base / f"{REPO_NAME}-runs" / ID
    wt.mkdir(parents=True)
    (base / "tmp" / ID).mkdir(parents=True)
    (base / "locks").mkdir()
    (base / "markers").mkdir()
    lock = base / "locks" / f"{REPO_NAME}@{ID}"
    lock.write_text("")
    old = time.time() - 600  # older than the two-minute "run still starting" grace
    os.utime(lock, (old, old))
    (base / "markers" / ID).write_text("")
    return tmp_path, base, wt, lock


def _reap(home, *extra, env=None):
    fn = _load().REAP_FN
    out = subprocess.run(
        ["bash", "-c", f'{fn}\nreap {REPO_NAME} {ID} {" ".join(extra)}; echo "RC=$?"'],
        env={**os.environ, "HOME": str(home), **(env or {})}, capture_output=True, text=True, timeout=60,
    )
    return int(out.stdout.strip().splitlines()[-1].removeprefix("RC="))


def test_a_dead_run_is_removed_completely(box):
    home, base, wt, lock = box
    assert _reap(home) == 0
    assert not wt.exists() and not (base / "tmp" / ID).exists() and not lock.exists() and not (base / "markers" / ID).exists()


def test_a_run_whose_lock_is_held_is_kept(box):
    home, base, wt, lock = box
    holder = subprocess.Popen(["bash", "-c", f'exec 8>"{lock}"; flock -n 8 && echo held; sleep 30'], stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        assert _reap(home) == 1
        assert wt.exists() and lock.exists()
    finally:
        holder.kill()


def test_a_run_with_a_process_in_its_worktree_is_kept(box):
    home, base, wt, lock = box
    orphan = subprocess.Popen(["sleep", "30"], cwd=wt)  # a test worker that never held the lock
    try:
        assert _reap(home) == 1
        assert wt.exists() and (base / "tmp" / ID).exists()
    finally:
        orphan.kill()


def test_a_keep_marker_protects_the_run(box):
    home, base, wt, lock = box
    (base / "keep").mkdir()
    (base / "keep" / ID).write_text("")
    assert _reap(home) == 1
    assert wt.exists()


def test_a_young_lock_is_left_alone_unless_it_is_the_runs_own_cleanup(box):
    home, base, wt, lock = box
    now = time.time()
    os.utime(lock, (now, now))
    assert _reap(home) == 1 and wt.exists()
    assert _reap(home, "own") == 0 and not wt.exists()


def test_nothing_outside_the_tool_directory_is_touched(box):
    home, base, wt, lock = box
    bystander = home / "keep-me"
    bystander.mkdir()
    (home / ".shipwright-f0" / "shipwright-runs").mkdir()  # another repo's runs
    other = home / ".shipwright-f0" / "shipwright-runs" / "other-deadbeef"
    other.mkdir()
    assert _reap(home) == 0
    assert bystander.exists() and other.exists()
