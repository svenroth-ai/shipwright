"""The other side of `merge=text` for a curated doc: two branches editing the SAME sentence
are a real conflict and `integrate_main` stops the serial drain with the doc named.
Split out of `test_parallel_merge_cascade_integration.py` to stay within the size limit."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import gitattributes_union as gu  # noqa: E402
from test_integrate_main import _git, _set_repo_identity, _write  # noqa: E402
from test_parallel_merge_cascade_integration import _ARCH, _ARCH_BASE, _append, _fake_regen  # noqa: E402
from tools import integrate_main, integrate_merge  # noqa: E402

pytestmark = [pytest.mark.scenario("SCN-07"), pytest.mark.covers("FR-01.11/AC147")]


def test_same_sentence_edit_of_a_curated_doc_blocks_the_drain(git_origin_repo, make_worktree, monkeypatch):
    """The other side of `merge=text`: two branches editing the SAME sentence of a curated
    doc are a real conflict. `integrate_main` must stop with the doc named, not keep both."""
    work, _origin = git_origin_repo
    _set_repo_identity(work)
    _write(work, ".gitattributes", gu.merge_into(None)[0])
    _write(work, _ARCH, _ARCH_BASE)
    _write(work, "shipwright_events.jsonl", '{"type":"phase_completed","id":"e0"}\n')
    _git(work, "add", "-A")
    _git(work, "commit", "-m", "seed")
    _git(work, "push", "origin", "main")
    monkeypatch.setattr(integrate_merge.rcc, "regenerate_tracked_snapshots", _fake_regen)

    for i, tag in enumerate(("aaaa", "bbbb")):
        wt = make_worktree(work, f"same-{tag}")
        p = wt / _ARCH
        p.write_text(p.read_text(encoding="utf-8").replace("- base aaaa", f"- {tag} rewrote it"), encoding="utf-8")
        _append(wt / "shipwright_events.jsonl",
                f'{{"type":"work_completed","adr_id":"iterate-{tag}","id":"evt-{tag}","commit":""}}')
        _git(wt, "commit", "-am", f"iterate {tag}")
        if i:
            result = integrate_main.integrate(wt, f"iterate-{tag}", do_fetch=True)
            assert result["status"] == "blocked", result
            assert _ARCH in result["blocking"], result
        else:
            _git(wt, "push", "origin", "HEAD:main")
