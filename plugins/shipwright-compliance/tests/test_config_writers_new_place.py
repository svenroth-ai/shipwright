"""R3-2: the compliance config writers make the new folder themselves once the writer switch is on."""

import pytest

from scripts.lib import audit_disclosure as disclosure


@pytest.mark.covers("FR-01.11")
def test_record_audit_run_creates_the_new_place(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(disclosure._sp, "FLIPPED", True)
    result = disclosure.record_audit_run(tmp_path, statuses=["ok"], any_fail=False)
    assert result.get("recorded") is True, result
    assert (tmp_path / ".shipwright" / "config" / "shipwright_compliance_config.json").is_file()
    assert not (tmp_path / "shipwright_compliance_config.json").exists()


@pytest.mark.covers("FR-01.11")
def test_update_compliance_creates_the_new_place(tmp_path, monkeypatch, capsys):
    import sys  # noqa: PLC0415

    from scripts.tools import update_compliance  # noqa: PLC0415
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    monkeypatch.setattr(update_compliance._sp, "FLIPPED", True)
    monkeypatch.setattr(update_compliance, "evidence_refusal", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["update_compliance.py", "--project-root", str(tmp_path), "--phase", "build"])
    code = update_compliance.main()
    assert code == 0, capsys.readouterr()
    assert (tmp_path / ".shipwright" / "config" / "shipwright_compliance_config.json").is_file()
    assert not (tmp_path / "shipwright_compliance_config.json").exists()
