"""The status.json projection writers hold loop.lock, so a projection never lands over a concurrent append (campaign dfp-generator, G8)."""

from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _campaign_status_fixtures import CAMPAIGN_MD

from lib import add_units as au
from lib import campaign_status_io as io


def _campaign(tmp_path: Path) -> Path:
    camp = tmp_path / ".shipwright" / "planning" / "iterate" / "campaigns" / "demo-campaign"
    camp.mkdir(parents=True)
    (camp / "campaign.md").write_text(CAMPAIGN_MD, encoding="utf-8")
    return camp


@pytest.mark.covers("FR-01.11/AC86")
def test_the_projection_reads_and_writes_status_json_while_it_holds_the_lock(tmp_path, monkeypatch):
    camp = _campaign(tmp_path)
    seen: list[str] = []

    @contextmanager
    def recording_lock(campaign_dir):
        seen.append(f"enter:{Path(campaign_dir).name}:{(camp / 'status.json').exists()}")
        yield
        seen.append(f"exit:{(camp / 'status.json').exists()}")

    monkeypatch.setattr(au, "status_lock", recording_lock)
    io.write_campaign_status(camp, tmp_path / "no-events.jsonl")
    assert seen == ["enter:demo-campaign:False", "exit:True"]   # status.json appears only between enter and exit


@pytest.mark.covers("FR-01.11/AC86")
def test_a_lock_timeout_is_reported_per_campaign_and_does_not_stop_the_resolver(tmp_path, monkeypatch):
    camp = _campaign(tmp_path)

    class TimedOut:
        def __init__(self, campaign_dir):
            self.campaign_dir = campaign_dir

        def __enter__(self):
            raise au.LockTimeout("loop.lock busy")

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(au, "status_lock", TimedOut)
    rel = camp.relative_to(tmp_path) / "status.json"
    out = io.regenerate_campaign_statuses(tmp_path, tmp_path / "no-events.jsonl", [str(rel)])
    assert out == {str(rel): "error"}
    assert not (camp / "status.json").exists()
