"""Pins for the WSL copy-back of triage cards: a card the suite run filed into the TRACKED
.shipwright/triage.jsonl must reach the Windows worktree, appended and never overwritten."""
import importlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.covers("FR-01.11/AC146")
CARD_A = '{"id": "trg-aaaaaaaa"}'
CARD_B = '{"id": "trg-bbbbbbbb"}'


@pytest.fixture(scope="module")
def results():
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        return importlib.import_module("f0_wsl_results")
    finally:
        sys.path.remove(str(REPO / "scripts"))


def test_new_cards_are_appended_and_known_ones_are_skipped(results, tmp_path):
    f = tmp_path / "triage.jsonl"
    f.write_text(CARD_A + "\n", encoding="utf-8")
    assert results.append_triage(f, [CARD_A, CARD_B, CARD_B]) is True
    assert f.read_text(encoding="utf-8") == CARD_A + "\n" + CARD_B + "\n"
    assert results.append_triage(f, [CARD_A, CARD_B]) is False


def test_a_file_without_trailing_newline_does_not_glue_two_cards(results, tmp_path):
    f = tmp_path / "triage.jsonl"
    f.write_bytes(CARD_A.encode())
    results.append_triage(f, [CARD_B])
    assert f.read_text(encoding="utf-8").splitlines() == [CARD_A, CARD_B]


@pytest.mark.skipif(not (sys.platform.startswith("linux") and shutil.which("bash") and shutil.which("git")), reason="needs Linux bash and git")
def test_copy_back_returns_cards_added_to_the_tracked_log(results, tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    base = home / results.ROOTDIR
    run_id, token = "r1", "abcd1234"
    wt = base / "shipwright-runs" / f"{run_id}-{token}"
    (wt / ".shipwright").mkdir(parents=True)
    git = ["git", "-c", "user.email=a@b", "-c", "user.name=t"]
    subprocess.run(["git", "init", "-q"], cwd=wt, check=True)
    (wt / ".shipwright" / "triage.jsonl").write_text(CARD_A + "\n")
    subprocess.run([*git, "add", "."], cwd=wt, check=True)
    subprocess.run([*git, "commit", "-qm", "x"], cwd=wt, check=True)
    marker = base / "markers" / f"{run_id}-{token}"
    marker.parent.mkdir(parents=True)
    marker.write_text("")
    past = time.time() - 100
    os.utime(marker, (past, past))
    with (wt / ".shipwright" / "triage.jsonl").open("a") as fh:
        fh.write(CARD_B + "\n")  # what the suite run filed in WSL: a modified TRACKED file
    win = tmp_path / "win"
    (win / ".shipwright").mkdir(parents=True)
    (win / ".shipwright" / "triage.jsonl").write_text(CARD_A + "\n")

    def local_bash(script, **_):
        r = subprocess.run(["bash", "-s"], input=script.encode(), capture_output=True, env={**os.environ, "HOME": str(home)})
        return subprocess.CompletedProcess(r.args, r.returncode, r.stdout.decode(), r.stderr.decode())

    monkeypatch.setattr(results, "wsl", local_bash)
    monkeypatch.setattr(results, "wpath", str)
    moved, errors = results.copy_back("shipwright", run_id, token, win, win, False)
    assert errors == []
    assert "wt:.shipwright/triage.jsonl" in moved
    assert (win / ".shipwright" / "triage.jsonl").read_text().splitlines() == [CARD_A, CARD_B]
