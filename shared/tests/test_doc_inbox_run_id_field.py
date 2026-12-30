"""Routing records must not use a field name a secret scanner reads as a credential (issue #1363)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.32")

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib import doc_bullets, doc_inbox  # noqa: E402
from tools.write_doc_bullet import write_doc_bullet  # noqa: E402

RUN = "iterate-2026-12-08-h1-publish-soundness"
# The word list of gitleaks' built-in `generic-api-key` rule, applied to field names.
SCANNER_WORDS = re.compile(r"access|auth|api|credential|creds|key|passw|secret|token", re.I)


def _note(root: Path) -> Path:
    docs = root / ".shipwright" / "agent_docs"
    docs.mkdir(parents=True)
    (docs / "conventions.md").write_text("# Conventions\n\n## Convention Updates\n", encoding="utf-8")
    return write_doc_bullet(root, "conventions", RUN, impact="convention", summary="keep ids stable",
                            entry_date="2026-12-08")


def _as_written_by_an_older_version(path: Path) -> None:
    record = json.loads(path.read_text(encoding="utf-8"))
    record["run_key"] = record.pop("run_id", record.get("run_key"))
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


@pytest.mark.covers("FR-01.32/AC170")
def test_a_new_record_has_no_field_name_a_secret_scanner_flags(tmp_path: Path) -> None:
    note = _note(tmp_path)
    doc_inbox.route(tmp_path)
    record = json.loads(doc_inbox.record_path(tmp_path, note.name).read_text(encoding="utf-8"))
    assert record["run_id"] == RUN
    assert [name for name in record if SCANNER_WORDS.search(name)] == []


@pytest.mark.covers("FR-01.32/AC170")
def test_an_old_record_of_a_waiting_note_is_renamed_at_the_next_release(tmp_path: Path) -> None:
    note = _note(tmp_path)
    doc_inbox.route(tmp_path)
    path = doc_inbox.record_path(tmp_path, note.name)
    _as_written_by_an_older_version(path)
    doc_inbox.route(tmp_path)
    record = json.loads(path.read_text(encoding="utf-8"))
    assert record["run_id"] == RUN and "run_key" not in record


@pytest.mark.covers("FR-01.32/AC170")
@pytest.mark.parametrize("field", ["run_id", "run_key"])
def test_an_applied_note_stays_noted_under_either_field_name(tmp_path: Path, field: str) -> None:
    folder = doc_bullets.routing_dir(tmp_path)
    folder.mkdir(parents=True)
    (folder / "x.json").write_text(json.dumps({field: RUN, "target": "conventions", "applied": True}),
                                   encoding="utf-8")
    assert RUN in doc_bullets.noted_runs(tmp_path, "conventions")


def test_an_applied_record_without_a_run_names_no_run(tmp_path: Path) -> None:
    folder = doc_bullets.routing_dir(tmp_path)
    folder.mkdir(parents=True)
    (folder / "x.json").write_text(json.dumps({"target": "conventions", "applied": True}), encoding="utf-8")
    assert doc_bullets.noted_runs(tmp_path, "conventions") == set()


@pytest.mark.covers("FR-01.32/AC170")
def test_a_release_keeps_an_old_applied_record_while_its_decision_is_open(tmp_path: Path) -> None:
    folder = doc_bullets.routing_dir(tmp_path)
    folder.mkdir(parents=True)
    drop = folder.parent / f"{RUN}_001.json"
    drop.write_text(json.dumps({"run_id": RUN}), encoding="utf-8")
    record = folder / "conventions--gone.json"
    record.write_text(json.dumps({"run_key": RUN, "target": "conventions", "applied": True}), encoding="utf-8")
    doc_inbox.route(tmp_path)
    assert record.exists()
