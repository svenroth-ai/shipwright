"""L1 tests of ``release.py prepare`` and ``aggregate`` with an injected runner (unit P3, FR-01.09).

No process is started: a fake runner answers by the key of each tool call and records the argv, so the tests prove what the
CLI asks of the existing tools, in which order, with which flags, and what it writes itself (the run state, the upgrade drop).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
pytestmark = pytest.mark.covers("FR-01.09/AC01")  # the tests prove the release steps behave as the requirement says; finer tags where a test names its AC

from lib import release_prepare, release_runstate
from lib.release_runner import CmdResult, Recorder

NOW = datetime(2026, 11, 23, 9, 30, 0, tzinfo=timezone.utc)
ROWS = [{"gate_id": "changelog.version-suggestion", "policy": "auto-default"},
        {"gate_id": "changelog.entry-preview", "policy": "auto-default"},
        {"gate_id": "changelog.out-of-sequence-continue", "policy": "orchestrator-approve"}]
SETUP = {"success": True, "last_tag": "v1.2.0", "commits_since_tag": 2, "branch": "release/next", "has_unreleased": True,
         "previous_tag_has_release": False, "suggested_version": "1.3.0", "version_reason": "new feature(s)"}


class Fake:
    """A runner that answers by key; ``answers[key]`` is a ``CmdResult`` field dict or a callable ``argv -> dict``."""

    def __init__(self, **answers):
        self.answers, self.calls, self.opts = answers, [], {}

    def __call__(self, key, argv, cwd, **opts):  # opts: the env= / timeout= a caller set (the last call of a key wins)
        self.calls.append((key, list(argv)))
        self.opts[key] = opts
        answer = self.answers.get(key, {})
        fields = answer(argv) if callable(answer) else answer
        return CmdResult(key, tuple(argv), fields.get("exit", 0), fields.get("stdout", ""), fields.get("stderr", ""))

    def keys(self):
        return [k for k, _ in self.calls]

    def argv(self, key):
        return next(a for k, a in self.calls if k == key)


def ok_runner(**over) -> Fake:
    base = {"context": {"stdout": json.dumps({"mode": "standalone", "requires_out_of_sequence_warning": False})},
            "setup": {"stdout": json.dumps(SETUP)}, "gates": {"stdout": json.dumps({"gates": ROWS})},
            "parse-commits": {"stdout": "[]"}, "tags-merged": {"stdout": "v1.2.0\nv1.2.0-rc.1\n"}, "tag-check": {"exit": 1},
            "migration-pages": {"stdout": ""}, "trunk-ahead-behind": {"stdout": "0\t0\n"}}  # U11: a trunk level with its origin
    return Fake(**{**base, **over})


def run_prepare(tmp_path, plugin_root, fake, **kw):
    return release_prepare.prepare(Recorder(fake, tmp_path), plugin_root, clock=lambda: NOW, **kw)


@pytest.mark.covers("FR-01.09/AC01")
def test_prepare_runs_the_prose_steps_in_order_and_returns_what_the_model_used_to_work_out(tmp_path, plugin_root):
    fake = ok_runner()
    code, out = run_prepare(tmp_path, plugin_root, fake)
    assert code == 0 and out["status"] == "ok"
    assert [k for k in fake.keys() if not k.startswith("trunk")][:6] == ["context", "setup", "gates", "parse-commits", "tags-merged", "tag-check"]
    assert fake.keys()[:3] == ["context", "setup", "trunk"]  # U11: the trunk is asked right after the setup, before anything is judged
    assert fake.argv("tags-merged") == ["git", "tag", "--merged", "HEAD"]
    assert fake.argv("parse-commits")[-4:] == ["--since", "v1.2.0", "--format", "json"]
    assert (out["version"], out["suggested"], out["version_reason"], out["mode"]) == ("1.3.0", "1.3.0", "new feature(s)", "standalone")
    assert out["notices"][0].startswith("====") and any("pipeline state will not be updated" in n for n in out["notices"])
    assert any(n.startswith("Notice: v1.2.0 has no GitHub Release") for n in out["notices"])


@pytest.mark.covers("FR-01.09/AC04")
def test_a_custom_version_replaces_the_suggestion_and_the_tag_is_looked_up_for_it(tmp_path, plugin_root):
    fake = ok_runner()
    _, out = run_prepare(tmp_path, plugin_root, fake, version="2.0.0")
    assert out["version"] == "2.0.0" and out["suggested"] == "1.3.0"
    assert fake.argv("tag-check")[-1] == "refs/tags/v2.0.0"


def test_a_token_that_does_not_resolve_stops_before_anything_else_runs(tmp_path, plugin_root):
    fake = ok_runner(context={"exit": 2, "stdout": json.dumps({"mode": "error"})})
    code, out = run_prepare(tmp_path, plugin_root, fake, phase_task_id="stale")
    assert (code, out["status"], out["reason"], out["mode"]) == (2, "stop", "mode_error", "error")
    assert fake.keys() == ["context"] and "--phase-task-id" in fake.argv("context")
    assert not release_runstate.state_path(tmp_path).exists()


def test_a_refused_setup_argument_is_reported_and_writes_nothing(tmp_path, plugin_root):
    fake = ok_runner(setup={"exit": 2, "stderr": "unrecognized arguments: --since"})
    code, out = run_prepare(tmp_path, plugin_root, fake)
    assert (code, out["reason"]) == (2, "setup_refused") and "--from" not in fake.argv("setup")  # P8b Q7: no --from
    assert not release_runstate.state_path(tmp_path).exists()


@pytest.mark.covers("FR-01.09/AC03")
def test_nothing_unreleased_is_a_result_with_exit_zero_and_no_run_state(tmp_path, plugin_root):
    fake = ok_runner(setup={"stdout": json.dumps({**SETUP, "has_unreleased": False, "commits_since_tag": 0})})
    code, out = run_prepare(tmp_path, plugin_root, fake)
    assert (code, out["status"], out["reason"]) == (0, "stop", "no_unreleased_changes")
    assert "gates" not in fake.keys() and not release_runstate.state_path(tmp_path).exists()


def test_a_missing_gate_catalog_stops_instead_of_guessing_the_answers(tmp_path, plugin_root):
    code, out = run_prepare(tmp_path, plugin_root, ok_runner(gates={"exit": 2, "stderr": "gate catalog unavailable"}))
    assert (code, out["reason"]) == (2, "gate_catalog_unavailable")


def test_no_tag_passes_an_empty_since_as_the_prose_does(tmp_path, plugin_root):
    fake = ok_runner(setup={"stdout": json.dumps({**SETUP, "last_tag": None, "suggested_version": "0.1.0"})})
    run_prepare(tmp_path, plugin_root, fake)
    assert fake.argv("parse-commits")[-4:] == ["--since", "", "--format", "json"]


def test_the_out_of_sequence_warning_and_the_gate_answers_are_returned(tmp_path, plugin_root):
    fake = ok_runner(context={"stdout": json.dumps({"mode": "standalone", "requires_out_of_sequence_warning": True,
                                                    "active_phases": ["project"]})})
    _, out = run_prepare(tmp_path, plugin_root, fake, autonomous=True)  # U11: the call's own switch, not the project's setting
    assert out["out_of_sequence_warning"] is True and out["active_phases"] == ["project"]
    assert out["gates"] == {"version": "auto", "preview": "auto", "out_of_sequence": "ask"}


def test_guided_standalone_asks_and_a_dispatched_run_never_does(tmp_path, plugin_root):
    _, guided = run_prepare(tmp_path, plugin_root, ok_runner())
    assert guided["gates"] == {"version": "ask", "preview": "ask", "out_of_sequence": "ask"}
    piped = ok_runner(context={"stdout": json.dumps({"mode": "pipeline"})})
    (tmp_path / "driven").mkdir()
    _, driven = run_prepare(tmp_path / "driven", plugin_root, piped)
    assert driven["gates"]["version"] == "auto" and driven["gates"]["preview"] == "auto"


@pytest.mark.covers("FR-01.09/AC01")
def test_prepare_stores_the_date_and_run_id_once_and_a_second_prepare_of_the_same_release_keeps_them(tmp_path, plugin_root):
    _, first = run_prepare(tmp_path, plugin_root, ok_runner())
    stored = json.loads(release_runstate.state_path(tmp_path).read_text(encoding="utf-8"))
    assert first["release"] == {"date": "2026-11-23", "run_id": "changelog-v1.3.0-20261123-093000", "reused": False,
                                "state_file": str(release_runstate.state_path(tmp_path))}
    assert (stored["version"], stored["release_date"], stored["run_id"]) == ("1.3.0", "2026-11-23", first["release"]["run_id"])
    later = datetime(2026, 11, 23, 18, 0, 0, tzinfo=timezone.utc)  # the same day, a resumed release
    _, second = release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: later)
    assert second["release"]["date"] == "2026-11-23" and second["release"]["run_id"] == first["release"]["run_id"]
    morning = datetime(2026, 11, 24, 8, 0, 0, tzinfo=timezone.utc)  # an abandoned look yesterday must not date today's release
    _, third = release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: morning)
    assert third["release"]["date"] == "2026-11-24" and third["release"]["run_id"] == first["release"]["run_id"]


def test_a_released_tag_or_another_version_starts_a_fresh_state(tmp_path, plugin_root):
    run_prepare(tmp_path, plugin_root, ok_runner())
    later = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    _, tagged = release_prepare.prepare(Recorder(ok_runner(**{"tag-check": {"exit": 0}}), tmp_path), plugin_root, clock=lambda: later)
    assert tagged["release"]["date"] == "2026-12-01"
    _, other = release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, version="9.9.9", clock=lambda: later)
    assert other["release"]["run_id"].startswith("changelog-v9.9.9-")


def test_the_run_id_of_the_environment_is_used_only_by_a_dispatched_run(tmp_path, plugin_root, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "given-by-the-orchestrator")
    piped = ok_runner(context={"stdout": json.dumps({"mode": "pipeline"})})
    _, out = run_prepare(tmp_path, plugin_root, piped)
    assert out["release"]["run_id"] == "given-by-the-orchestrator"
    other = tmp_path / "standalone"; other.mkdir()
    _, stale = run_prepare(other, plugin_root, ok_runner())  # a leftover variable is not a run id
    assert stale["release"]["run_id"] == "changelog-v1.3.0-20261123-093000"


def test_an_unfinished_state_older_than_two_days_is_an_abandoned_release_not_an_interrupted_one(tmp_path, plugin_root):
    run_prepare(tmp_path, plugin_root, ok_runner())
    weeks = datetime(2026, 12, 20, 8, 0, 0, tzinfo=timezone.utc)
    _, again = release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: weeks)
    assert again["release"]["date"] == "2026-12-20" and again["release"]["reused"] is False


@pytest.mark.parametrize(("over", "reason"), [
    ({"parse-commits": {"exit": 1, "stderr": "bad ref"}}, "parse_commits_failed"),
    ({"setup": {"stdout": json.dumps({**SETUP, "suggested_version": None})}}, "no_version"),
    ({"migration-pages": {"exit": 128, "stderr": "bad revision"}}, "upgrade_notes_query_failed")])
def test_prepare_stops_with_a_named_reason_instead_of_carrying_on_with_missing_facts(tmp_path, plugin_root, over, reason):
    code, out = run_prepare(tmp_path, plugin_root, ok_runner(**over))
    assert code != 0 and out["status"] == "stop" and out["reason"] == reason
    assert not release_runstate.state_path(tmp_path).exists()


def test_a_damaged_state_file_is_never_trusted(tmp_path):
    path = release_runstate.state_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    assert release_runstate.load(tmp_path) is None
    path.write_text(json.dumps({"schema": 1, "version": "1.0.0"}), encoding="utf-8")
    assert release_runstate.load(tmp_path) is None
    for bad in ({"release_date": "tomorrow", "run_id": "ok"}, {"release_date": "2026-11-23", "run_id": "../../etc"}):
        path.write_text(json.dumps({"schema": 1, "version": "1.0.0", **bad}), encoding="utf-8")
        assert release_runstate.load(tmp_path) is None  # the shape is checked on read: no path built from an unchecked id
