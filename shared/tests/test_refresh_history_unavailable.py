"""A refresh never delivers evidence that says the commit history could not be read (FR-01.10 AC26).

The change-history and dashboard generators write one fixed line when git history
could not be read; ``produce`` refuses on it. The generator side of the same
constants is pinned in the compliance plugin's tests.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
# UNCONDITIONAL, in this order (ADR-045, same as test_compliance_refresh_produce).
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

from _compliance_refresh_fixtures import BASE, DASHBOARD, RUN, all_ok, git, seed_repo  # noqa: E402
from history_marker import (  # noqa: E402
    AI_SHARE_UNAVAILABLE,
    CHANGE_HISTORY,
    CHANGE_HISTORY_UNAVAILABLE,
    unreadable_history_documents,
)
from tools import compliance_refresh_produce as produce_mod  # noqa: E402


def _writes(rel: str, line: str):
    """A producer that appends ``line`` to one document, identically on every pass."""
    seen: dict[str, bytes] = {}

    def regenerate(root: Path, _run_id: str):
        path = root / rel
        seen.setdefault(rel, path.read_bytes())
        path.write_bytes(seen[rel] + f"\n{line}\n".encode("utf-8"))
        return all_ok()

    return regenerate


@pytest.mark.covers("FR-01.10/AC26")
@pytest.mark.parametrize("rel,line", [
    (CHANGE_HISTORY, CHANGE_HISTORY_UNAVAILABLE),
    (DASHBOARD, AI_SHARE_UNAVAILABLE),
])
@pytest.mark.parametrize("allow_shrink", [False, True])
def test_unreadable_history_is_refused_and_rewound(tmp_path, monkeypatch, rel, line, allow_shrink):
    root = seed_repo(tmp_path / "repo")
    before = (root / rel).read_bytes()
    original = produce_mod.converge
    monkeypatch.setattr(
        produce_mod, "converge",
        lambda r, run_id: original(r, run_id, regenerate=_writes(rel, line)))

    result, payload = produce_mod.produce(root, RUN, BASE, None, allow_shrink=allow_shrink)

    assert result["status"] == "history_unavailable"
    assert result["unreadable"] == [rel]
    assert "git" in result["detail"]
    assert payload == {}
    assert (root / rel).read_bytes() == before


@pytest.mark.covers("FR-01.10/AC26")
def test_a_quoted_marker_inside_a_longer_line_is_not_a_refusal():
    payload = {DASHBOARD: f"| card | {AI_SHARE_UNAVAILABLE} |\n".encode("utf-8")}
    assert unreadable_history_documents(payload) == []


@pytest.mark.covers("FR-01.10/AC26")
def test_a_crlf_document_is_still_recognised():
    payload = {CHANGE_HISTORY: f"# x\r\n{CHANGE_HISTORY_UNAVAILABLE}\r\n".encode("utf-8")}
    assert unreadable_history_documents(payload) == [CHANGE_HISTORY]


@pytest.mark.covers("FR-01.10/AC26")
def test_the_release_entry_point_delivers_nothing(tmp_path, monkeypatch, capsys):
    from tools import refresh_compliance_docs

    root = seed_repo(tmp_path / "repo")
    before = (root / CHANGE_HISTORY).read_bytes()
    original = produce_mod.converge
    monkeypatch.setattr(
        produce_mod, "converge",
        lambda r, run_id: original(r, run_id, regenerate=_writes(CHANGE_HISTORY, CHANGE_HISTORY_UNAVAILABLE)))

    code = refresh_compliance_docs.main(["--project-root", str(root), "--stage", "--allow-shrink"])

    report = json.loads(capsys.readouterr().out)
    assert code == 1
    assert report["status"] == "history_unavailable"
    assert (root / CHANGE_HISTORY).read_bytes() == before
    assert git(root, "diff", "--cached", "--name-only").stdout == ""


@pytest.mark.covers("FR-01.10/AC26")
def test_the_checked_documents_are_documents_the_refresh_produces():
    from lib.churn_merge import COMPLIANCE_MDS

    assert {CHANGE_HISTORY, DASHBOARD} <= set(COMPLIANCE_MDS)
