"""The shrink override a release forwards covers the documents the operator named, and no other (#1346)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from _compliance_refresh_fixtures import DASHBOARD, RUN, all_ok, seed_repo  # noqa: E402

from lib.compliance_refresh import REFRESH_SET  # noqa: E402
from tools import compliance_refresh_produce as produce_lib  # noqa: E402
from tools import refresh_compliance_docs as docs  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.09/AC17")
FIRST, SECOND = sorted(REFRESH_SET)[:2]


@pytest.fixture
def shrunk(monkeypatch):
    """Two documents far below their committed size."""
    monkeypatch.setattr(produce_lib, "head_blob", lambda _root, rel: b"x" * 100 if rel in (FIRST, SECOND) else None)
    return {FIRST: b"x", SECOND: b"x"}


def test_only_the_named_document_is_let_through(shrunk, tmp_path):
    assert set(produce_lib.floor_violations(tmp_path, shrunk, allow_shrink=frozenset({FIRST}))) == {SECOND}
    assert set(produce_lib.floor_violations(tmp_path, shrunk, allow_shrink=frozenset())) == {FIRST, SECOND}
    assert produce_lib.floor_violations(tmp_path, shrunk, allow_shrink=True) == {}


def test_an_emptied_document_is_never_let_through(shrunk, tmp_path):
    assert set(produce_lib.floor_violations(tmp_path, {**shrunk, FIRST: b""}, allow_shrink=frozenset({FIRST, SECOND}))) == {FIRST}


@pytest.mark.parametrize("spelled", ["{doc}", "./{doc}"])
def test_the_entry_point_waives_the_named_document_and_says_by_how_much(tmp_path, monkeypatch, capsys, spelled):
    root = seed_repo(tmp_path / "repo")

    def shrink(r, *_a, **_k):
        (r / DASHBOARD).write_text("# short\n", encoding="utf-8")
        return True, 2, all_ok()

    monkeypatch.setattr(produce_lib, "converge", shrink)
    code = docs.main(["--project-root", str(root), "--stage", "--run-id", RUN, "--allow-shrink-only", spelled.format(doc=DASHBOARD)])
    report = json.loads(capsys.readouterr().out)
    assert (code, report["status"]) == (0, "ok"), report
    assert report["allow_shrink"]["waived"] == [DASHBOARD] and report["allow_shrink"]["reasons"][DASHBOARD]


def test_a_name_that_is_no_evidence_document_is_rejected(tmp_path, capsys):
    with pytest.raises(SystemExit) as stopped:
        docs.main(["--project-root", str(tmp_path), "--stage", "--allow-shrink-only", "dashboard.md"])
    assert stopped.value.code == 2 and "not an evidence document" in capsys.readouterr().err
