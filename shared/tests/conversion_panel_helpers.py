"""A tiny plugin repository with candidate tests for the panel tests (campaign dfp-binding, G12), on top of the binding helpers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_binding_helpers import COVER_AC1, COVER_AC2, DEFINITION, T, build, pytest_file  # noqa: E402,F401
from lib import conversion_panel as panel  # noqa: E402
from lib import conversion_panel_auth as auth  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402

BOUND1 = pytest_file(COVER_AC1 + "def test_core():\n    import core\n    assert core.core() == 1\n")
BOUND2 = pytest_file(COVER_AC2 + "def test_helper():\n    import helper\n    assert helper.helper() == 1\n")
# names a script of the weight inventory (the hook command) and imports ``lonely``: it keeps ``lonely`` tested without being a candidate
GATE = pytest_file("def test_gate():\n    import lonely\n    assert lonely.lonely() == 2\n    assert 'promised.py'\n")
CAND_A = pytest_file("def test_alone_a():\n    import lonely\n    assert lonely.lonely() == 2\n")
BASE = {"test_bound1.py": BOUND1, "test_bound2.py": BOUND2, "test_gate.py": GATE}


def repo(root: Path, candidates: dict[str, str] | None = None, extra: dict | None = None) -> Path:
    """A plugin whose bound tests reach ``core`` and ``helper``; ``candidates`` are more test files (default: one eligible candidate)."""
    return build(root, {**BASE, **(candidates if candidates is not None else {"test_cand_a.py": CAND_A})}, extra)


def view(root: Path):
    return open_view(root)


ID = f"{T}/test_cand_a.py::test_alone_a"
NOW = "2026-12-06T10:00:00+00:00"


def verdict(d="remove", needs=False, reason="it checks nothing else covers"):
    return {"disposition": d, "reason": reason, "needs_promise": needs}


def reply(d="remove", **kw):
    return {"status": "success", "feedback": json.dumps(verdict(d, **kw)), "route": "openrouter"}


class Fake:
    """A transport that answers per voice and counts what leaves the machine."""

    def __init__(self, **answers):
        self.answers, self.calls = answers, []

    def __call__(self, voice, system, user):
        self.calls.append((voice, system, user))
        a = self.answers.get(voice, reply())
        return {"model": {"gpt": "openai/gpt-6.2-sol", "glm": "z-ai/glm-5.3"}[voice], **a}


class Ledger(auth.Ledger):
    pass


def make(tmp_path, candidates=None, extra=None, *, orphans=()):
    root = repo(tmp_path, candidates, extra)
    d = tmp_path / "t0"
    d.mkdir()
    rec, _ = panel.prepare(DEFINITION, view(root), d / "panel.json", tree_commit="c1", orphans=orphans, now=lambda: NOW)
    return root, d, rec


def ask_all(rec, root, d, transport, budget=10, internal="remove"):
    by = panel.dossiers(DEFINITION, view(root), rec)
    ledger = Ledger(d / "ledger.json", budget)
    panel.external(rec, by, ledger=ledger, transport=transport, authorized={"confirmed_by": "op", "call_budget": budget}, why="", now=lambda: NOW)
    rep = d / "replies"
    rep.mkdir(exist_ok=True)
    for c in rec["candidates"].values():
        if internal is not None:
            (rep / f"{c['id']}.{c['dossier'][:16]}.json").write_text(json.dumps(verdict(internal)), encoding="utf-8")
    panel.internal(rec, rep, None, lambda: NOW)
    return ledger


def finish(rec, root, d):
    return panel.finish(rec, DEFINITION, view(root), d / "panel.json", root / DEFINITION["findings_file"], now=lambda: NOW)
