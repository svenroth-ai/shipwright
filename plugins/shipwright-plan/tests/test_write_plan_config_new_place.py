"""R3-2: ``write-plan-config.py`` makes the new folder itself once the writer switch is on."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "checks" / "write-plan-config.py"


@pytest.mark.covers("FR-01.11")
def test_write_plan_config_creates_the_new_place(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("write_plan_config_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(mod._sp, "FLIPPED", True)
    monkeypatch.setattr(sys, "argv", ["write-plan-config.py", "--project-root", str(tmp_path), "--status", "in_progress"])
    assert mod.main() == 0
    assert (tmp_path / ".shipwright" / "config" / "shipwright_plan_config.json").is_file()
    assert not (tmp_path / "shipwright_plan_config.json").exists()
