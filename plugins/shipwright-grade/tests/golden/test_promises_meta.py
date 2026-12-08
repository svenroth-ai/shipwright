"""The promise list, the promise lock and the rules a promise test follows (programme P18, P19, P21).

The lock (``promise.lock.json``) is written by ``shared/testkit/golden_lock.py --promise-only``. A
promise test that is added, removed, re-anchored or changed in what it asserts fails here until the
lock is written again, which after the campaign's gate needs a recorded approval.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import socket

import golden_lock as gl
import promise_hash as ph
import pytest

from . import GOLDEN_DIR, REPO_ROOT, launcher

pytestmark = pytest.mark.covers("FR-01.18")

SPEC = REPO_ROOT / gl.DEFAULT_SPEC
ALLOWED_MODULES = {"__future__", "html", "os", "pytest"}  # and ``promise_support``, the way to the driver
FORBIDDEN_TEXT = ("SKILL.md", "subprocess", "sys.executable", "scripts/", "grade.py", "ReplayDriver")


def _entries():
    return json.loads((GOLDEN_DIR / "promise_list.json").read_text(encoding="utf-8"))["promises"]


def _checks(entry):
    return [entry["check"], *entry.get("more_checks", [])]


def _promise_files():
    return sorted(GOLDEN_DIR.glob(gl.PROMISE_GLOB))


def _promise_tests():
    """``{path::name: covers ids}`` of every promise test."""
    found = {}
    for path in _promise_files():
        source = path.read_text(encoding="utf-8")
        for name in ph.tests_in(source):
            found[f"{path.relative_to(REPO_ROOT).as_posix()}::{name}"] = ph.covers_of(name, source)
    return found


def _spec_acs():
    block = SPEC.read_text(encoding="utf-8").split("### FR-01.18 —", 1)[1].split("\n### FR-", 1)[0]
    block = block.split("\n<a ", 1)[0]
    return {m.group(1): " ".join(m.group(2).split())
            for m in re.finditer(r"\(E\) \[(AC\d+)\] (.*?)(?=\n- \(|\Z)", block, re.S)}


def test_every_criterion_has_one_entry_anchored_to_its_current_text():
    texts, entries = _spec_acs(), _entries()
    assert [e["id"] for e in entries] == [f"FR-01.18/{ac}" for ac in sorted(texts)]
    for entry in entries:
        ac = entry["source"]["heading_path"][-1]
        assert entry["id"].endswith("/" + ac) and entry["source"]["file"] == gl.DEFAULT_SPEC
        assert entry["source"]["content_hash"] == hashlib.sha256(texts[ac].encode()).hexdigest(), (
            f"the text of {ac} changed: review the sentence and the test, then re-hash")
        assert entry["status"] == "passing" and entry["sentence"] and entry["decision"], ac


def test_every_promise_test_is_bound_by_the_entry_of_its_criterion_and_only_by_that():
    bound = {c["id"]: e["id"] for e in _entries() for c in _checks(e)}
    assert _promise_tests() == {test: [ac] for test, ac in bound.items()}


def test_only_the_consent_promise_rests_on_the_recorded_calls():
    assert {e["id"] for e in _entries() if e["oracle"] == "trace"} == {"FR-01.18/AC08"}
    assert {e["oracle"] for e in _entries()} == {"test", "trace"}


def test_promise_tests_reach_the_plugin_only_through_the_driver():
    assert _promise_files()
    for path in _promise_files():
        source = path.read_text(encoding="utf-8")
        assert not [word for word in FORBIDDEN_TEXT if word in source], path.name
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.ImportFrom):
                assert (node.level, node.module) == (1, "promise_support") or (
                    node.level == 0 and node.module in ALLOWED_MODULES), f"{path.name}: {node.module}"
            elif isinstance(node, ast.Import):
                assert {a.name for a in node.names} <= ALLOWED_MODULES, path.name
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                assert all(a.asname is None for a in node.names), path.name


def test_the_promise_lock_holds_and_names_every_promise_test():
    assert gl.promise_lock_problems(REPO_ROOT, GOLDEN_DIR, SPEC) == []
    lock = json.loads((GOLDEN_DIR / gl.PROMISE_LOCK).read_text(encoding="utf-8"))["promises"]
    assert set(lock) == set(_promise_tests())


def test_a_git_command_that_contacts_a_remote_is_told_apart_from_a_local_one():
    for words in ("fetch origin", "remote show origin", "remote prune origin", "submodule update",
                  "archive --remote=https://example.invalid/r HEAD"):
        assert launcher._networked_git(["git", *words.split()]), words
    for words in ("log -1", "remote get-url origin", "remote set-url origin x", "branch --remotes"):
        assert not launcher._networked_git(["git", *words.split()]), words


def test_a_program_or_a_socket_past_the_seams_is_recorded(tmp_path):
    log = {"log": str(tmp_path / "calls.jsonl")}
    with pytest.raises(OSError):
        launcher._guard(log)(["no-such-program-for-this-test", "https://example.invalid"])
    with pytest.raises(OSError):
        launcher._guard(log)("no-such-program-for-this-test --to https://example.invalid")  # a shell string
    with pytest.raises(OSError):
        launcher._no_sockets(log)("example.invalid", 443)
    with socket.socket() as sock, pytest.raises(OSError):
        launcher._no_sockets(log)(sock, ("example.invalid", 443))  # as a method: the address comes last
    recorded = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert recorded == [
        {"argv": ["no-such-program-for-this-test", "https://example.invalid"], "exit": launcher.UNSEAMED},
        {"argv": ["shell", "no-such-program-for-this-test --to https://example.invalid"], "exit": launcher.UNSEAMED},
        {"argv": ["socket", "example.invalid"], "exit": launcher.UNSEAMED},
        {"argv": ["socket", "('example.invalid', 443)"], "exit": launcher.UNSEAMED}]
