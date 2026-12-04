"""R3-2: ``write_run_config`` makes the new folder itself once the writer switch is on."""

import pytest

import write_run_config as wrc


@pytest.mark.covers("FR-01.11")
def test_write_run_config_creates_the_new_place(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(wrc._sp, "FLIPPED", True)
    written = wrc.write_run_config(tmp_path, "supabase-nextjs")
    assert written == tmp_path / ".shipwright" / "config" / "shipwright_run_config.json"
    assert written.is_file() and not (tmp_path / "shipwright_run_config.json").exists()
