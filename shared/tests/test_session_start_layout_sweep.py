"""R1e-2c: the SessionStart sweep over every moved file, driven in-process (a subprocess is invisible to diff coverage)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "shared" / "scripts"))
sys.path.insert(0, str(REPO / "shared" / "testkit"))
import layout_states as ls  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def _hook():
    spec = importlib.util.spec_from_file_location("ss_hook", REPO / "shared" / "scripts" / "hooks" / "session_start_using_shipwright.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ss_hook"] = mod
    spec.loader.exec_module(mod)
    return mod


def _prompts(tmp_path: Path) -> Path:
    d = tmp_path / "prompts"
    d.mkdir()
    (d / "using-shipwright.md").write_text("ROUTING TEXT", encoding="utf-8")
    return d


def test_a_fault_in_any_moved_file_is_told_to_the_model_without_a_run_config(tmp_path, capsys):
    hook = _hook()
    ls.two_copies(tmp_path, "audit_config")
    out = json.loads(hook.run(project_root=tmp_path, session_id="s1", prompts_dir=_prompts(tmp_path)))
    assert "both_copies" in json.dumps(out) and "ROUTING TEXT" in json.dumps(out)
    assert "both_copies" in capsys.readouterr().err


def test_a_healthy_non_project_stays_silent(tmp_path):
    assert _hook().run(project_root=tmp_path, session_id="s2", prompts_dir=_prompts(tmp_path)) == ""


def test_one_odd_file_does_not_silence_the_sweep(tmp_path, monkeypatch):
    hook = _hook()

    class Boom:
        LayoutError = type("LayoutError", (Exception,), {})

        @staticmethod
        def keys_of(**_):
            return ("a", "b")

        @staticmethod
        def path(key, root):
            if key == "a":
                raise OSError("locked")
            raise Boom.LayoutError("both_copies: b")

    monkeypatch.setattr(hook, "_sp", Boom)
    assert hook._layout_faults(tmp_path) == ["both_copies: b"]


def test_an_older_shared_tree_without_the_moves_filter_is_not_swept(tmp_path, monkeypatch):
    hook = _hook()

    class Old:
        @staticmethod
        def keys_of():
            return ("a",)

    monkeypatch.setattr(hook, "_sp", Old)
    assert hook._layout_faults(tmp_path) == []


def test_an_older_shared_tree_still_tells_the_model_about_a_run_config_fault(tmp_path, monkeypatch, capsys):
    hook = _hook()
    ls.two_copies(tmp_path, "run_config")
    real = hook._sp

    class Old:
        LayoutError = real.LayoutError
        path = staticmethod(real.path)

    monkeypatch.setattr(hook, "_sp", Old)
    out = hook.run(project_root=tmp_path, session_id="s9", prompts_dir=_prompts(tmp_path))
    assert "both_copies" in out and "both_copies" in capsys.readouterr().err


def test_a_failing_run_config_probe_keeps_the_faults_already_collected(tmp_path, monkeypatch):
    hook = _hook()

    class Flaky:
        LayoutError = type("LayoutError", (Exception,), {})
        keys_of = staticmethod(lambda **_: ("audit_config",))

        @staticmethod
        def path(key, root):
            if key == "run_config":
                raise OSError("locked")
            raise Flaky.LayoutError("both_copies: audit")

    monkeypatch.setattr(hook, "_sp", Flaky)
    out = hook.run(project_root=tmp_path, session_id="s10", prompts_dir=_prompts(tmp_path))
    assert "both_copies: audit" in out
