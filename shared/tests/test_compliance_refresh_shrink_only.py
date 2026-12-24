"""The shrink override a release forwards covers the documents the operator named, and no other (#1346)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lib.compliance_refresh import REFRESH_SET  # noqa: E402
from tools import compliance_refresh_produce as produce_lib  # noqa: E402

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
