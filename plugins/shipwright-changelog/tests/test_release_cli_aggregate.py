"""L1 tests of ``release.py aggregate`` (split from ``test_release_cli.py``)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib import release_aggregate, release_runstate
from lib.release_runner import Recorder

from .test_release_cli import (  # noqa: E402
    NOW,
    Fake,
    ok_runner,
    run_prepare,
)

pytestmark = pytest.mark.covers("FR-01.09/AC01")  # the tests prove the release steps behave as the requirement says; finer tags where a test names its AC


# ---- aggregate -------------------------------------------------------------------------------

AGG_OK = {"stdout": json.dumps({"version": "1.3.0", "section_action": "inserted", "changelog_updated": True, "section_written": "## [1.3.0]",
                                "legacy_unreleased_bullets": 0, "legacy_unreleased_bullet_texts": []})}


def run_aggregate(tmp_path, plugin_root, fake, **kw):
    return release_aggregate.aggregate(Recorder(fake, tmp_path), plugin_root, clock=lambda: NOW, **kw)


@pytest.mark.covers("FR-01.09/AC10")
def test_the_preview_passes_dry_run_never_fail_if_empty_and_writes_no_state(tmp_path, plugin_root):
    fake = Fake(**{"aggregate-dry": AGG_OK, "tag-check": {"exit": 1}})
    code, out = run_aggregate(tmp_path, plugin_root, fake, version="1.3.0", dry_run=True)
    argv = fake.argv("aggregate-dry")
    assert code == 0 and "--dry-run" in argv and "--fail-if-empty" not in argv
    assert fake.keys() == ["tag-check", "aggregate-dry", "decisions-dry"] and not release_runstate.state_path(tmp_path).exists()


@pytest.mark.covers("FR-01.09/AC03")
def test_the_real_run_always_passes_fail_if_empty_then_numbers_the_decisions_and_stores_the_state(tmp_path, plugin_root):
    fake = Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}, "decisions": {}})
    code, out = run_aggregate(tmp_path, plugin_root, fake, version="1.3.0")
    argv = fake.argv("aggregate")
    assert code == 0 and "--fail-if-empty" in argv and "--dry-run" not in argv
    assert fake.keys() == ["tag-check", "aggregate", "decisions"] and out["decisions"] == {"exit": 0}
    assert release_runstate.load(tmp_path)["release_date"] == "2026-11-23"


@pytest.mark.covers("FR-01.09/AC07")
def test_every_call_reads_the_stored_date_and_an_explicit_date_overrides_it(tmp_path, plugin_root):
    release_runstate.save(tmp_path, {"schema": 1, "version": "1.3.0", "release_date": "2026-01-15", "run_id": "r1",
                                    "created_at": "2026-11-23T08:00:00+00:00"})
    fake = Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}})
    run_aggregate(tmp_path, plugin_root, fake, version="1.3.0")
    assert fake.argv("aggregate")[fake.argv("aggregate").index("--release-date") + 1] == "2026-01-15"
    fake = Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}})
    _, out = run_aggregate(tmp_path, plugin_root, fake, version="1.3.0", release_date="2026-02-01")
    assert out["release"]["date"] == "2026-02-01" and release_runstate.load(tmp_path)["release_date"] == "2026-02-01"
    assert release_runstate.load(tmp_path)["run_id"] == "r1"


@pytest.mark.covers("FR-01.09/AC08")
def test_a_refused_rerun_keeps_the_aggregators_exit_code_and_does_nothing_after_it(tmp_path, plugin_root):
    fake = Fake(aggregate={"exit": 1, "stderr": "ERROR: the section on record disagrees"}, **{"tag-check": {"exit": 1}})
    code, out = run_aggregate(tmp_path, plugin_root, fake, version="1.3.0", fallback_entries=[("Fixed", "x")])
    assert code == 1 and out["status"] == "failed" and out["reason"] == "aggregator_refused"
    assert "decisions" not in fake.keys() and not release_runstate.state_path(tmp_path).exists()
    assert out["commands"][-1]["stderr"] == "ERROR: the section on record disagrees"


@pytest.mark.covers("FR-01.09/AC05")
def test_cherry_picked_bullets_are_written_before_the_aggregator_and_only_on_a_real_run(tmp_path, plugin_root):
    fake = Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}})
    run_aggregate(tmp_path, plugin_root, fake, version="1.3.0", fallback_entries=[("Fixed", "A cherry-picked fix")])
    keys = fake.keys()
    assert keys.index("fallback-append") < keys.index("aggregate")
    argv = fake.argv("fallback-append")
    assert argv[argv.index("--category") + 1] == "Fixed" and argv[argv.index("--bullet") + 1] == "A cherry-picked fix"  # P8b F9: a drop file
    dry = Fake(**{"aggregate-dry": AGG_OK, "tag-check": {"exit": 1}})
    run_aggregate(tmp_path, plugin_root, dry, version="1.3.0", dry_run=True, fallback_entries=[("Fixed", "x")])
    assert "fallback-append" not in dry.keys()


def test_a_failed_fallback_append_or_decision_numbering_stops_the_release(tmp_path, plugin_root):
    fake = Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}, "fallback-append": {"exit": 2}})
    code, out = run_aggregate(tmp_path, plugin_root, fake, version="1.3.0", fallback_entries=[("Fixed", "x")])
    assert code == 1 and out["reason"] == "fallback_entry_failed" and "aggregate" not in fake.keys()
    fake = Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}, "decisions": {"exit": 3}})
    code, out = run_aggregate(tmp_path, plugin_root, fake, version="1.3.0")
    assert code == 3 and out["status"] == "failed" and out["reason"] == "decisions_numbering_failed"


def test_aggregate_reads_an_old_unfinished_state_of_its_own_version_prepare_alone_starts_a_release(tmp_path, plugin_root):
    release_runstate.save(tmp_path, {"schema": 1, "version": "1.3.0", "release_date": "2026-10-01", "run_id": "r-old",
                                    "created_at": "2026-10-01T08:00:00+00:00"})
    fake = Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}})
    _, out = run_aggregate(tmp_path, plugin_root, fake, version="1.3.0")
    assert out["release"]["date"] == "2026-10-01" and out["release"]["run_id"] == "r-old"  # aggregate keeps what prepare stored, even across midnight


def test_a_malformed_fallback_entry_is_refused_not_dropped(tmp_path):
    import release
    with pytest.raises(SystemExit):
        release.main(["aggregate", "--project-root", str(tmp_path), "--version", "1.3.0", "--fallback-entry", "no-colon"],
                     runner=Fake())


def test_the_cli_main_prints_json_and_returns_the_exit_code(tmp_path, capsys):
    import release
    fake = Fake(aggregate={"exit": 1, "stderr": "boom"}, **{"tag-check": {"exit": 1}})
    code = release.main(["aggregate", "--project-root", str(tmp_path), "--version", "1.3.0"], runner=fake)
    captured = capsys.readouterr()
    assert code == 1 and json.loads(captured.out)["status"] == "failed" and "boom" in captured.err
    code = release.main(["aggregate", "--project-root", str(tmp_path), "--version", "1.3.0", "--fallback-entry", "Fixed:a:b"],
                        runner=Fake(aggregate=AGG_OK, **{"tag-check": {"exit": 1}}))
    assert code == 0
    assert Path(release.__file__).name == "release.py"


def test_a_new_dispatch_names_its_own_run_and_bad_version_or_date_arguments_are_refused(tmp_path, plugin_root, monkeypatch):
    import release
    run_prepare(tmp_path, plugin_root, ok_runner())
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "second-dispatch")
    _, out = run_prepare(tmp_path, plugin_root, ok_runner(context={"stdout": json.dumps({"mode": "pipeline"})}))
    assert out["release"]["run_id"] == "second-dispatch" and out["release"]["reused"] is True
    for bad in (["--version", "1.3"], ["--version", "1.3.0", "--release-date", "2026-1-5"]):  # P8b Q8: v1.3.0 is taken as 1.3.0
        with pytest.raises(SystemExit):
            release.main(["aggregate", "--project-root", str(tmp_path), *bad], runner=Fake())
