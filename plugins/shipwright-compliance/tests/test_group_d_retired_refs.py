"""D2 and retired requirements.

A change recorded while a requirement was live stays a true record after the
requirement moves to ``Removed Requirements``. D2 must accept it, and must still
report an id the spec does not list at all.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit import group_d  # noqa: E402

_HEADER = "| ID | Name | Priority | Description |\n|----|------|----------|-------------|\n"
_LIVE = "| FR-01.01 | Task board | Must | Shows every task on one board. |\n"
_RETIRED = "| FR-01.02 | Health check | Must | Reports whether the service is live. |\n"


def _d2(tmp_path: Path, refs: list[str], *, live: str = _LIVE):
    spec_dir = tmp_path / ".shipwright" / "planning" / "01-adopted"
    spec_dir.mkdir(parents=True)
    (spec_dir / "spec.md").write_text(
        f"## Functional Requirements\n\n{_HEADER}{live}"
        f"\n### Removed Requirements\n\n{_HEADER}{_RETIRED}",
        encoding="utf-8",
    )
    event = {"type": "work_completed", "ts": "2026-04-01T00:00:00+00:00",
             "affected_frs": refs}
    (tmp_path / "shipwright_events.jsonl").write_text(
        json.dumps(event) + "\n", encoding="utf-8")
    return next(f for f in group_d.run(tmp_path, None, None) if f.check_id == "D2")


@pytest.mark.covers("FR-01.10/AC29")
def test_a_reference_to_a_retired_requirement_is_accepted(tmp_path):
    d2 = _d2(tmp_path, ["FR-01.01", "FR-01.02"])
    assert d2.status == "pass", d2.detail


@pytest.mark.covers("FR-01.10/AC29")
def test_an_unknown_id_is_still_reported_and_the_retired_one_is_not(tmp_path):
    d2 = _d2(tmp_path, ["FR-01.02", "FR-99.99"])
    assert d2.status == "fail"
    assert "FR-99.99" in d2.detail
    assert "FR-01.02" not in d2.detail


@pytest.mark.covers("FR-01.10/AC29")
def test_with_every_requirement_retired_an_unknown_id_is_a_stale_reference(tmp_path):
    """The spec was read, so the unknown id is stale, not "unreadable"."""
    d2 = _d2(tmp_path, ["FR-99.99"], live="")
    assert d2.status == "fail"
    assert "not in current spec" in d2.detail
    assert "could be read" not in d2.detail
