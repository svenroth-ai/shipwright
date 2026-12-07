"""The release commit carries the second decision index once it exists, and never names it before.

A path that matches nothing makes git refuse the whole commit (D21), and a project that never replaced a decision has no
``decision_log_index_superseded.md``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from lib import release_aggregate, release_commit
from lib.release_runner import CmdResult, Recorder

pytestmark = pytest.mark.covers("FR-01.11/AC115")

_SUPERSEDED = ".shipwright/agent_docs/decision_log_index_superseded.md"


def _write(root: Path, rel: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text("x\n", encoding="utf-8")


def test_the_second_index_joins_the_release_pathspec_only_when_it_exists(tmp_path):
    _write(tmp_path, ".shipwright/agent_docs/decision_log.md")
    log, _, paths = release_commit.commit_pathspec(tmp_path, {})
    assert _SUPERSEDED not in log and _SUPERSEDED not in paths
    _write(tmp_path, _SUPERSEDED)
    log, _, paths = release_commit.commit_pathspec(tmp_path, {})
    assert _SUPERSEDED in log and _SUPERSEDED in paths


@pytest.mark.covers("FR-01.11/AC114")
@pytest.mark.parametrize("dry_run, slot", [(False, "decisions"), (True, "decisions_preview")])
def test_the_aggregate_result_names_the_decisions_the_release_left_on_disk(tmp_path, dry_run, slot):
    kept = 'aggregated 0\nKEPT-DROPS: [{"drop": "a_001.json", "reason": "ADR-001 is not in decision_log.md"}]'

    def runner(key, argv, cwd, **opts):
        return CmdResult(key, tuple(argv), 0, kept if key.startswith("decisions") else "{}")

    plugin = Path(__file__).resolve().parents[1]
    code, out = release_aggregate.aggregate(Recorder(runner, tmp_path), plugin, version="1.3.0", dry_run=dry_run)
    assert code == 0 and out[slot]["kept_drops"][0]["drop"] == "a_001.json"
