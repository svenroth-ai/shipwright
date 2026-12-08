"""A completed change says whether every test group ran (FR-01.11 AC130).

Composes the real F0 retention writer with the reader finalization uses, then
the event overlay and write guards around the resulting ``tests.scope``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared"))
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

from lib.events_amend import apply_amendments  # noqa: E402
from scripts.tools.f0_run_scope import published_scope, stamp_scope  # noqa: E402
from scripts.tools.suite_retention import Retention  # noqa: E402
from scripts.tools.suite_units import Unit  # noqa: E402
from tests_block import validate_amended_tests, validate_tests_block  # noqa: E402

RUN = "iterate-2026-12-07-scope"


def _published(root: Path) -> list[Path]:
    base = root / ".shipwright" / "runs" / "f0-evidence" / "published"
    return list(base.iterdir()) if base.is_dir() else []


def _publish(root: Path, *, skip: bool = False, extra: dict | None = None, run_id: str = RUN):
    (root / "tests").mkdir(parents=True, exist_ok=True)
    unit = Unit(id="a", cwd=".", target="tests")
    retention = Retention(root, run_id)
    retention.record(unit, root / "absent.xml", "pass")
    if skip:
        retention.record_skipped(Unit(id="b", cwd=".", target="tests"), "unreached")
        retention.extra["unit_selection"] = {"full": False, "skipped": {"b": "unreached"}}
    retention.extra.update(extra or {})
    assert retention.publish() is not None


@pytest.mark.covers("FR-01.11/AC130")
@pytest.mark.parametrize("kwargs,expected", [
    ({}, "full"),
    ({"extra": {"diff_gated_markers": [{"marker": "slow", "skipped": False}]}}, "full"),
    ({"skip": True}, "diff"),
    ({"extra": {"resumed": {"units": {}}}}, "diff"),
    ({"extra": {"diff_gated_markers": [{"marker": "slow", "skipped": True}]}}, "diff"),
])
def test_scope_comes_from_the_runners_own_record(tmp_path, kwargs, expected):
    _publish(tmp_path, **kwargs)
    assert published_scope(tmp_path, RUN) == expected


@pytest.mark.covers("FR-01.11/AC130")
def test_finalization_overrides_a_typed_value(tmp_path):
    _publish(tmp_path, skip=True)
    event = {"tests": {"passed": 1, "total": 1, "scope": "full"}}
    stamp_scope(event, tmp_path, RUN)
    assert event["tests"]["scope"] == "diff"


@pytest.mark.covers("FR-01.11/AC130")
def test_no_record_means_no_claim_and_says_so(tmp_path, capsys):
    _publish(tmp_path, run_id="iterate-2026-12-07-other")
    event = {"tests": {"passed": 1, "total": 1, "scope": "full"}}
    stamp_scope(event, tmp_path, RUN)
    assert "scope" not in event["tests"]
    assert "tests.scope left out" in capsys.readouterr().err
    untouched: dict = {}
    stamp_scope(untouched, tmp_path, RUN)
    assert untouched == {}


@pytest.mark.covers("FR-01.11/AC130")
def test_write_guards_and_amendment_overlay():
    validate_tests_block({"passed": 1, "total": 1, "scope": "diff"})
    with pytest.raises(ValueError, match="scope"):
        validate_tests_block({"passed": 1, "total": 1, "scope": "partial"})
    with pytest.raises(ValueError, match="scope"):
        validate_amended_tests({"passed": 1, "total": 1, "scope": "full"})
    validate_amended_tests({"passed": 1, "total": 1})

    events = [
        {"id": "e1", "tests": {"passed": 1, "total": 2, "scope": "diff"}},
        {"type": "event_amended", "amends": "e1", "fields": {"tests": {"passed": 2, "total": 2}}},
    ]
    for deep in (False, True):
        assert apply_amendments(events, deep=deep)[0]["tests"] == {"passed": 2, "total": 2, "scope": "diff"}


@pytest.mark.covers("FR-01.11/AC130")
def test_the_newest_attempt_of_a_run_wins(tmp_path):
    for age, kwargs, expected in ((200, {}, "full"), (100, {"extra": {"resumed": {}}}, "diff")):
        before = set(_published(tmp_path))
        _publish(tmp_path, **kwargs)
        (new,) = set(_published(tmp_path)) - before
        stamp = time.time() - age
        os.utime(new, (stamp, stamp))
        assert published_scope(tmp_path, RUN) == expected


@pytest.mark.covers("FR-01.11/AC130")
def test_an_unclear_record_makes_no_claim(tmp_path):
    _publish(tmp_path)
    (run_dir,) = _published(tmp_path)
    manifest = run_dir / "manifest.json"
    for body in ({"run_id": RUN, "units": [{"unit_id": "a", "outcome": "quarantined"}]},
                 {"run_id": RUN, "units": []}, {"run_id": RUN, "units": "x"}):
        manifest.write_text(json.dumps(body), encoding="utf-8")
        assert published_scope(tmp_path, RUN) is None


@pytest.mark.covers("FR-01.11/AC130")
def test_record_event_refuses_a_typed_scope_in_an_amendment(tmp_path, monkeypatch, capsys):
    from tools import record_event

    monkeypatch.setattr(sys, "argv", [
        "record_event.py", "--project-root", str(tmp_path), "--type", "event_amended",
        "--amends", "evt-1", "--fields", json.dumps({"tests": {"passed": 1, "total": 1, "scope": "full"}})])
    try:
        code = record_event.main()
    except (SystemExit, ValueError) as exc:
        code = getattr(exc, "code", 1) or str(exc)
    assert code not in (0, None)
    output = capsys.readouterr()
    assert "scope" in output.out + output.err + str(code)
    log = tmp_path / "shipwright_events.jsonl"
    assert not log.exists() or "event_amended" not in log.read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.11/AC130")
def test_a_fresh_finalize_process_stamps_the_marker_on_the_event(tmp_path):
    """The real CLI in its own interpreter: F0 record on disk -> finalize -> event log."""
    _publish(tmp_path, skip=True)
    extras = {"change_type": "tooling", "none_reason": "wiring probe",
              "tests": {"passed": 1, "total": 1}}
    done = subprocess.run(
        [sys.executable, str(REPO_ROOT / "shared" / "scripts" / "tools" / "finalize_iterate.py"),
         "--project-root", str(tmp_path), "--run-id", RUN, "--event-extras-json", json.dumps(extras)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    log = tmp_path / "shipwright_events.jsonl"
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    (recorded,) = [e for e in events if e.get("type") == "work_completed"]
    assert recorded["tests"]["scope"] == "diff", done.stderr[-2000:]


@pytest.mark.covers("FR-01.11/AC130")
def test_a_record_pruned_while_read_costs_the_marker_only(tmp_path, monkeypatch, capsys):
    from scripts.tools import f0_run_scope

    def gone(*_args):
        raise FileNotFoundError("pruned by another session")

    monkeypatch.setattr(f0_run_scope, "find_published_run", gone)
    event = {"tests": {"passed": 1, "total": 1}}
    stamp_scope(event, tmp_path, RUN)
    assert event == {"tests": {"passed": 1, "total": 1}}
    assert "tests.scope left out" in capsys.readouterr().err
