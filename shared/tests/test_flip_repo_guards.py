"""Guards for this repo after the flip (root-files campaign R3-4, doubt-review follow-ups).

* the root keeps only the pointer stub and the event log: a branch cut before the flip that merges a root
  settings file or ledger would stop every flipped session with ``root_after_flip``;
* the shipped plugin versions never fall below the flip release: a hotfix cut below it would flip the writers
  while the migration tool refuses that version.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "shared" / "scripts"))

from lib import root_files_gates as gates  # noqa: E402
from lib import shipwright_paths as sp  # noqa: E402


def _triple(version: str):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)  # a pre-release or build suffix never counts (as in the gate)
    return tuple(int(x) for x in m.groups()) if m else None


def _tracked_root_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", "--", ":(top,glob)*"], cwd=REPO, capture_output=True,
                         text=True, check=True).stdout
    return [p for p in out.split("\0") if p and "/" not in p]


@pytest.mark.covers("FR-01.11")
def test_no_moved_file_is_tracked_at_the_root_but_the_stub():
    moved = {sp.legacy_rel(k) for k in sp.keys_of(moves=True)}
    stray = sorted(f for f in _tracked_root_files() if f in moved and f != "shipwright_run_config.json")
    assert stray == [], f"settings or ledgers tracked at the root after the flip: {stray}"


@pytest.mark.covers("FR-01.11")
def test_the_root_run_config_is_the_pointer_stub_and_the_real_one_is_at_the_new_place():
    from lib import shipwright_pointer as ptr  # noqa: PLC0415
    assert ptr.classify((REPO / sp.legacy_rel("run_config")).read_bytes()).kind == "stub"
    assert (REPO / sp.new_rel("run_config")).is_file()


@pytest.mark.covers("FR-01.11")
def test_every_shipped_version_is_at_or_above_the_flip_release():
    flip = _triple(gates.FLIP_RELEASE)
    slots = [REPO / ".claude-plugin" / "marketplace.json", *sorted((REPO / "plugins").glob("*/.claude-plugin/plugin.json"))]
    low = []
    for p in slots:
        doc = json.loads(p.read_text(encoding="utf-8"))
        versions = [doc["version"]] if "version" in doc else []
        versions += [e["version"] for e in doc.get("plugins", []) if "version" in e]
        low += [f"{p.relative_to(REPO).as_posix()}: {v}" for v in versions if (_triple(v) or (0, 0, 0)) < flip]
    assert low == [], f"versions below the flip release {gates.FLIP_RELEASE}: {low}"
