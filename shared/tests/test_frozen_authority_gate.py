"""The F11 gate of frozen-file authority on real git repos (the pure rules are in test_frozen_authority.py)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent
for _p in (str(_HERE), str(_HERE.parent / "scripts"), str(_HERE.parent / "scripts" / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from frozen_authority_support import BRIEF, BRIEF_TEXT, DELTAS, GUARD, HELPER, LOCK, PROSE, RUN, TRACE, commit_deltas, d, git, make_repo, write  # noqa: E402
from verifiers.frozen_authority import check_frozen_authority  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC108")


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    return make_repo(tmp_path, monkeypatch)


def test_verifier_passes_when_no_deltas_file_is_in_the_diff(repo):
    write(repo, "a.txt", "x")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "x")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is True and "no new approved delta" in r.detail


def test_verifier_refuses_a_new_entry_without_authority(repo):
    commit_deltas(repo, [d(HELPER)])
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "needs authority" in r.detail


def test_verifier_resolves_a_brief_decision_against_the_base_not_the_branch(repo, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_LOOP_UNIT_ID", "A1a")
    commit_deltas(repo, [d(HELPER, "brief_decision", f"{BRIEF}#FC-1")])
    assert check_frozen_authority(repo, RUN, "").ok is True
    # a row added by the branch itself is no decision made before the unit
    write(repo, BRIEF, BRIEF_TEXT + "| FC-7 | A1a | plugins/** | self-made |\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "brief")
    commit_deltas(repo, [d(HELPER, "brief_decision", f"{BRIEF}#FC-1"), d(PROSE, "brief_decision", f"{BRIEF}#FC-7")])
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "FC-7 is not a row" in r.detail


def test_verifier_accepts_an_iterate_authority_for_prose_and_counts_only_new_entries(repo):
    old = d(PROSE, "iterate", "older-run")
    commit_deltas(repo, [old])
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "iterate/x")
    git(repo, "checkout", "-q", "-b", "iterate/y")
    new = d("plugins/shipwright-changelog/skills/changelog/SKILL.md", "iterate", RUN)
    commit_deltas(repo, [old, new], {"plugins/shipwright-changelog/skills/changelog/SKILL.md": "t"})
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is True and r.detail.startswith("1 new approved delta")


def test_verifier_reads_the_signed_ac_record_of_the_run(repo):
    rec = {"kind": "frozen", "seq": 1, "items": [{"kind": "change", "ac": "FR-01.09/AC01", "decided_by": "operator", "confirmed": True}], "decisions": [{"answered_via": "inline"}]}
    commit_deltas(repo, [d(HELPER, "iterate_confirmation", RUN)], {f".shipwright/planning/iterate/{RUN}/ac-record.jsonl": json.dumps(rec) + "\n"})
    assert check_frozen_authority(repo, RUN, "").ok is True


def test_verifier_treats_a_unit_run_as_unattended(repo, monkeypatch):
    rec = {"kind": "frozen", "seq": 1, "items": [{"kind": "change", "ac": "x", "decided_by": "operator", "confirmed": True}], "decisions": [{"answered_via": "operator"}]}
    commit_deltas(repo, [d(HELPER, "iterate_confirmation", RUN)], {f".shipwright/planning/iterate/{RUN}/ac-record.jsonl": json.dumps(rec) + "\n"})
    monkeypatch.setenv("SHIPWRIGHT_LOOP_UNIT_ID", "A1a")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "unattended" in r.detail


def test_verifier_fails_closed_on_a_deltas_file_that_is_not_a_list(repo):
    write(repo, DELTAS, "{not json")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "broken")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "not a JSON list" in r.detail


def test_verifier_refuses_a_repin_that_changes_the_lock_and_empties_the_deltas_file(repo):
    write(repo, DELTAS, json.dumps([d(PROSE, "iterate", "older")]))     # an earlier approval stands at the base
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "older")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    commit_deltas(repo, [], {LOCK: '{"files": {}}'})                    # the re-pin: lock rewritten, entries gone, no new entry
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "no operator entry" in r.detail and LOCK in r.detail and DELTAS in r.detail


def test_verifier_accepts_a_repin_only_with_the_operators_own_entry_per_changed_guard_path(repo):
    commit_deltas(repo, [d(LOCK, "chat", reason="Sven 2026-12-06: re-pin approved")], {LOCK: '{"files": {}}'})
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is True and r.detail.startswith("1 new approved delta") and "exceptions: EXCEPTION " in r.detail   # the exception shows on a pass


def test_verifier_fails_closed_when_git_cannot_read_the_deltas_file_at_the_head(repo, monkeypatch):
    commit_deltas(repo, [d(PROSE, "iterate", RUN)])
    import verifiers.frozen_authority as va
    real = va._show
    monkeypatch.setattr(va, "_show", lambda root, ref, rel: ("error", "") if rel.endswith("approved_deltas.json") and ref == "HEAD" else real(root, ref, rel))
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "fail closed" in r.detail


def test_verifier_reads_the_records_own_unattended_flag_when_the_environment_is_gone(repo):
    rec = {"kind": "frozen", "seq": 1, "unattended": True, "items": [{"kind": "change", "ac": "x", "decided_by": "operator", "confirmed": True}],
           "decisions": [{"answered_via": "operator"}]}
    commit_deltas(repo, [d(HELPER, "iterate_confirmation", RUN)], {f".shipwright/planning/iterate/{RUN}/ac-record.jsonl": json.dumps(rec) + "\n"})
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "unattended" in r.detail


def test_verifier_takes_an_explicit_commit_argument(repo):
    commit_deltas(repo, [d(PROSE, "iterate", RUN)])
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    assert check_frozen_authority(repo, RUN, sha).ok is True


def test_a_conftest_or_pyproject_that_no_lock_froze_is_no_guard(repo):
    for rel in ("plugins/shipwright-build/tests/conftest.py", "plugins/shipwright-run/pyproject.toml"):
        write(repo, rel, "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "ordinary change")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is True and r.detail == "no new approved delta in the diff"


def test_a_conftest_that_the_base_lock_froze_is_a_guard(repo):
    write(repo, "conftest.py", "x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "touches a frozen conftest")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "conftest.py" in r.detail and "no operator entry" in r.detail


def test_an_answer_typed_in_the_chat_is_shown_as_an_exception(repo):
    rec = {"kind": "frozen", "seq": 1, "items": [{"kind": "change", "ac": "x", "decided_by": "operator", "confirmed": True}],
           "decisions": [{"answered_via": "inline"}]}
    commit_deltas(repo, [d(HELPER, "iterate_confirmation", RUN)], {f".shipwright/planning/iterate/{RUN}/ac-record.jsonl": json.dumps(rec) + "\n"})
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is True and "exceptions: EXCEPTION " in r.detail and "iterate_confirmation" in r.detail


def test_a_frozen_file_edited_with_no_entry_is_refused_whatever_the_freeze_test_does(repo):
    write(repo, TRACE, '{"a": 1}'+chr(10))
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "edit a frozen trace")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and TRACE in r.detail and "no approved delta names this content" in r.detail


def test_a_frozen_file_edited_with_an_entry_for_its_content_passes_the_hash_check(repo):
    import hashlib
    text = '{"a": 1}'+chr(10)
    entry = {**d(TRACE, "brief_decision", f"{BRIEF}#FC-2"), "after": hashlib.sha256(text.encode()).hexdigest()}
    entry["scenario"] = TRACE
    write(repo, BRIEF, BRIEF_TEXT.replace("other/**", "plugins/**"))
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "brief")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    commit_deltas(repo, [entry], {TRACE: text})
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is True, r.detail


def test_deleting_the_locks_without_touching_the_deltas_file_is_refused(repo):
    git(repo, "rm", "-q", LOCK)
    git(repo, "commit", "-m", "drop the lock")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "golden.lock.json" in r.detail


def test_a_renamed_frozen_file_is_seen_as_deleted(repo):
    git(repo, "mv", TRACE, TRACE.replace("S15", "S16"))
    git(repo, "commit", "-m", "rename a frozen trace")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and TRACE in r.detail and "deleted" in r.detail


def test_a_frozen_file_removed_on_purpose_needs_the_lock_to_stop_naming_it(repo):
    git(repo, "rm", "-q", TRACE)
    git(repo, "commit", "-m", "remove the trace, lock still names it")
    assert check_frozen_authority(repo, RUN, "").ok is False
    lock = {"files": {"conftest.py": "x", "plugins/shipwright-changelog/pyproject.toml": "y"}}
    write(repo, LOCK, json.dumps(lock))
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "re-pin without it")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "golden.lock.json" in r.detail and TRACE not in r.detail      # only the guard entry for the lock is missing now
    write(repo, DELTAS, json.dumps([d(LOCK, "chat", reason="Sven: the trace is removed on purpose")]))
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "guard entry")
    assert check_frozen_authority(repo, RUN, "").ok is True


def test_a_re_pin_of_another_lock_does_not_excuse_an_unpinned_edit(repo):
    write(repo, TRACE, '{"a": 2}'+chr(10))
    write(repo, "plugins/shipwright-changelog/tests/golden/promise.lock.json", "{}")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "edit a trace, add a promise lock")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "no approved delta names this content" in r.detail


def test_a_new_pytest_ini_under_a_frozen_plugin_is_a_guard(repo):
    write(repo, "plugins/shipwright-changelog/tests/pytest.ini", "[pytest]"+chr(10))
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "adds a pytest config")
    r = check_frozen_authority(repo, RUN, "")
    assert r.ok is False and "pytest.ini" in r.detail


def test_a_project_that_froze_nothing_never_goes_red(tmp_path):
    git(tmp_path, "init", "-b", "main")
    write(tmp_path, "conftest.py", "x = 1"+chr(10))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-m", "only trunk name, no corroborated base")
    write(tmp_path, "pyproject.toml", "a"+chr(10))
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-m", "ordinary")
    r = check_frozen_authority(tmp_path, RUN, "")
    assert r.ok is True and r.detail == "no new approved delta in the diff"


def test_verifier_skips_outside_git(tmp_path):
    assert check_frozen_authority(tmp_path, RUN, "").is_skipped


def test_cli_prints_every_new_delta_exceptions_first_and_exits_by_the_result(repo, capsys):
    from check_frozen_authority import main
    commit_deltas(repo, [d(PROSE, "iterate", RUN), d(GUARD, "chat", reason="Sven: approved in chat")])
    assert main(["--project-root", str(repo), "--run-id", RUN]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("EXCEPTION ") and "guard" in lines[0] and lines[1].startswith(PROSE)
    commit_deltas(repo, [d(PROSE, "iterate", RUN), d(GUARD, "chat", reason="Sven: approved in chat"), d(HELPER)])
    assert main(["--project-root", str(repo), "--run-id", RUN]) == 1
    assert "PROBLEM" in capsys.readouterr().out
    commit_deltas(repo, [d(HELPER, "brief_decision", f"{BRIEF}#FC-1")])
    assert main(["--project-root", str(repo), "--run-id", RUN]) == 1                            # no unit known: an A1a row fits nobody
    capsys.readouterr()
    assert main(["--project-root", str(repo), "--run-id", RUN, "--unit", "A1a"]) == 0            # the orchestrator names the unit
