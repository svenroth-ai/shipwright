"""R1e-2 (BRIEF 12.c): the security finalizer reads two copies of the project config as "pipeline mode"."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(Path(__file__).resolve().parents[3] / "shared" / "testkit"))
import layout_states as ls  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def _load():
    """By sentinel name (see test_finalize_security_compliance): the ``tools`` slot may belong to a sibling plugin."""
    sentinel = "_test_security_finalize_layout_error"
    spec = importlib.util.spec_from_file_location(sentinel, PLUGIN_ROOT / "scripts" / "tools" / "finalize_security_compliance.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[sentinel] = mod
    spec.loader.exec_module(mod)
    return mod


def test_a_project_config_in_two_places_is_pipeline_mode(tmp_path):
    ls.two_copies(tmp_path, "project_config")
    assert _load()._is_pipeline_mode(tmp_path) is True
