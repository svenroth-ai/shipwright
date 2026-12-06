"""The banner names the audit of the release first; on-demand runs are a second clause (agent-docs A1a).

The record is a file of its own (``.shipwright/compliance/release-audit.json``) that only the release writes; the
compliance config's ``last_audit`` / ``last_full_audit`` stay on-demand and can never replace it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from scripts.audit import run_audit
from scripts.lib._audit_disclosure_render import freshness_note, render_consistency_audit
from scripts.lib.audit_disclosure import CONFIG_FILE, record_audit_run

_SHARED_LIB = str(Path(__file__).resolve().parents[3] / "shared" / "scripts" / "lib")
_added = _SHARED_LIB not in sys.path
if _added:
    sys.path.append(_SHARED_LIB)
import release_audit_record as rar  # noqa: E402

if _added:
    sys.path.remove(_SHARED_LIB)

_AS_OF = "2026-12-05T12:00:00+00:00"
_SHA = "abc1234" + "0" * 33


def _release(root: Path, **over) -> None:
    block = {"kind": "release", "release": "v0.38.0", "base_commit": _SHA, "ran_at": "2026-12-04T09:00:00+00:00",
             "scope": "release", "verdict": "fail", "open_findings": 3, "checks": {"total": 9, "pass": 6, "fail": 3, "skip": 0},
             "verified": True}
    block.update(over)
    rar.write(root, block)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "proj").mkdir()
    return tmp_path / "proj"


@pytest.mark.covers("FR-01.10/AC07")
def test_the_note_names_the_release_and_its_base_commit_first(root: Path):
    _release(root)
    note = freshness_note(root, as_of=_AS_OF)
    assert note == "Consistency-audit: Audit for release v0.38.0 (base abc1234), ran 2026-12-04: 3 open findings"


@pytest.mark.covers("FR-01.10/AC07")
def test_an_on_demand_run_is_a_second_clause_not_the_headline(root: Path):
    _release(root)
    record_audit_run(root, statuses=["pass"], any_fail=False, ran_at="2026-12-05T08:00:00+00:00")
    note = freshness_note(root, as_of=_AS_OF)
    assert note.startswith("Consistency-audit: Audit for release v0.38.0 (base abc1234), ran 2026-12-04: 3 open findings; on demand: last run 2026-12-05")
    assert "\n" not in note
    section = "\n".join(render_consistency_audit(root, as_of=_AS_OF))
    assert section.index("Audit for release v0.38.0") < section.index("On-demand runs: last run 2026-12-05")


@pytest.mark.covers("FR-01.10/AC07")
def test_an_unverified_release_audit_says_so(root: Path):
    _release(root, verified=False)
    assert freshness_note(root, as_of=_AS_OF).endswith("3 open findings, unverified")
    assert "unverified" in "\n".join(render_consistency_audit(root, as_of=_AS_OF))


@pytest.mark.covers("FR-01.10/AC07")
def test_an_on_demand_run_never_changes_the_release_slot(root: Path):
    _release(root)
    before = (root / rar.REL).read_bytes()
    record_audit_run(root, statuses=["pass", "fail"], any_fail=True, scope="A,B", ran_at="2026-12-05T08:00:00+00:00")
    record_audit_run(root, statuses=["pass"], any_fail=False, ran_at="2026-12-05T09:00:00+00:00")
    assert (root / rar.REL).read_bytes() == before
    assert rar.SLOT not in json.loads((root / CONFIG_FILE).read_text(encoding="utf-8"))


@pytest.mark.covers("FR-01.10/AC07")
def test_the_real_cli_on_demand_run_leaves_the_release_slot_alone(root: Path):
    (root / "shipwright_run_config.json").write_text('{"status": "in_progress"}\n', encoding="utf-8")
    _release(root)
    before = (root / rar.REL).read_bytes()
    assert run_audit.main(["--project-root", str(root)]) in (0, 1)
    assert "last_audit" in json.loads((root / CONFIG_FILE).read_text(encoding="utf-8"))   # the run really happened
    assert (root / rar.REL).read_bytes() == before


@pytest.mark.covers("FR-01.10/AC07")
def test_without_a_release_record_the_note_is_what_it_always_was(root: Path):
    assert freshness_note(root, as_of=_AS_OF) == "Consistency-audit: never run"
    record_audit_run(root, statuses=["pass"], any_fail=False, ran_at="2026-12-05T08:00:00+00:00")
    assert freshness_note(root, as_of=_AS_OF) == "Consistency-audit: last run 2026-12-05 (same day) — PASS"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_damaged_release_record_reads_unknown_never_as_no_audit(root: Path):
    path = root / rar.REL
    path.parent.mkdir(parents=True)
    path.write_text("{nope", encoding="utf-8")
    assert "release audit record unreadable" in freshness_note(root, as_of=_AS_OF)
    assert "unreadable" in "\n".join(render_consistency_audit(root, as_of=_AS_OF))
