"""A flipped plugin meets a legacy-layout repo, and a migrated one (root-files campaign R3-4, hand-off from R3-3).

The main matrix runs the hooks with the switch off (the dual-read lookup). Here the same hooks run as the
flipped release does: over a migrated repo they still inject their guidance, and over an unmigrated repo (the
files still at the root) they must neither crash nor write anything: the project is not touched until it is
migrated (``root_after_flip``).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / "shared" / "scripts" / "lib"))

import hook_matrix as hm  # noqa: E402
import hook_matrix_fixture as fx  # noqa: E402

PLUGINS = REPO / "plugins"
CASES = hm.distinct(hm.per_tool(hm.enumerate_hooks(PLUGINS)), PLUGINS)
#: One hook per event kind is enough to prove the flipped lookup is safe; the full matrix covers the rest.
SAMPLE = [c for c in CASES if c.plugin in ("shipwright-build", "shipwright-iterate") and
          c.event in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop")]


def _settings(snap):
    """The part of a snapshot a flipped hook must not touch before the repo is migrated: the root settings and
    registers, anything under the new place, and the git index (runtime records and run markers may be written;
    the event log is a root ``shipwright_*`` name and counts: no hook may append to it)."""
    return {k: v for k, v in snap.items() if k.startswith(".shipwright/config/") or k == fx._GIT_STATE
            or ("/" not in k and (k.startswith("shipwright_") or k == "audit_config.json"))}


@pytest.fixture(scope="module")
def templates(tmp_path_factory):
    return fx.build_templates(tmp_path_factory.mktemp("hook-matrix-flipped-templates"))


@pytest.fixture(autouse=True)
def _flipped(monkeypatch):
    monkeypatch.setenv(hm.FLIPPED_ENV, "1")


@pytest.mark.covers("FR-01.11")
def test_the_sample_is_not_empty():
    assert SAMPLE


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("case", SAMPLE, ids=[c.case_id() for c in SAMPLE])
def test_a_flipped_hook_leaves_an_unmigrated_repo_alone(case, templates, tmp_path):
    root = fx.copy_fixture(templates[fx.LEGACY][0], tmp_path / "p")
    before = fx.snapshot(root)
    run = hm.run_hook(case, PLUGINS, root)
    assert not run.launch_error
    assert "Traceback (most recent call last)" not in run.stderr, run.stderr[-800:]
    assert run.returncode in (0, 2), run.stderr[-800:]   # None = the hook hung or was killed
    assert _settings(fx.snapshot(root)) == _settings(before)   # no setting written, moved, staged or committed


@pytest.mark.covers("FR-01.11")
def test_a_flipped_session_start_still_serves_a_migrated_repo(templates, tmp_path):
    (case,) = [c for c in CASES if c.event == "SessionStart" and c.plugin == "shipwright-build"]
    root = fx.copy_fixture(templates[fx.MIGRATED][0], tmp_path / "p")
    run = hm.run_hook(case, PLUGINS, root)
    assert run.returncode == 0 and "additionalContext" in run.stdout and "Shipwright" in run.stdout
