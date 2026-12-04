"""R3-2: ``save_build_config`` makes the new folder itself once the writer switch is on."""

import pytest

from lib import config


@pytest.mark.covers("FR-01.11")
def test_save_build_config_creates_the_new_place(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(config._sp, "FLIPPED", True)
    config.save_build_config(tmp_path, {"auto_push": True})
    assert (tmp_path / ".shipwright" / "config" / "shipwright_build_config.json").is_file()
    assert not (tmp_path / "shipwright_build_config.json").exists()
    assert config.load_build_config(tmp_path)["auto_push"] is True
