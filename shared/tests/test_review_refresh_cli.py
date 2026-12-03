"""``review_refresh.py`` argument handling."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_review_refresh import REFRESH, _args, _call, _cascade, _git  # noqa: E402
from test_review_states import _identity, _seal, unit  # noqa: E402,F401

pytestmark = pytest.mark.covers("FR-01.11/AC75")


def test_an_unsafe_run_id_is_a_usage_error_not_a_traceback(unit):  # noqa: F811
    project, _ = unit
    rc, out = _call(REFRESH, "refresh", "--project-root", str(project), "--run-id", "../x")
    assert rc == 2 and "unsafe" in out


def test_head_is_resolved_and_an_unresolvable_head_is_an_error(unit):  # noqa: F811
    project, reviewed = unit
    _cascade(project, reviewed)
    _seal(project)
    short = _refresh_at(project, "HEAD")
    assert short["head"] == _git(project, "rev-parse", "HEAD")
    rc, out = _call(REFRESH, "refresh", *_args(project, "--head", "nonexistent-ref"))
    assert rc == 1 and json.loads(out)["success"] is False


def _refresh_at(project: Path, head: str) -> dict:
    rc, out = _call(REFRESH, "refresh", *_args(project, "--head", head))
    assert rc == 0, out
    return json.loads(out)
