"""R3-2: ``write-project-config.py`` makes the new folder itself once the writer switch is on."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "checks" / "write-project-config.py"


@pytest.mark.covers("FR-01.11")
def test_write_project_config_creates_the_new_place(tmp_path, monkeypatch, capsys):
    (tmp_path / ".shipwright" / "planning").mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("write_project_config_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.syspath_prepend(str(SCRIPT.parents[1]))
    spec.loader.exec_module(mod)
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(mod._sp, "FLIPPED", True)
    monkeypatch.setattr(sys, "argv", ["write-project-config.py", "--planning-dir", str(tmp_path / ".shipwright" / "planning"),
                                      "--profile", "supabase-nextjs", "--scope", "full_app", "--status", "in_progress"])
    code = mod.main()
    assert code == 0, capsys.readouterr()
    assert (tmp_path / ".shipwright" / "config" / "shipwright_project_config.json").is_file()
    assert not (tmp_path / "shipwright_project_config.json").exists()
