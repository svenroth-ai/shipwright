"""Self-heal of the curated agent-docs (AC147): an old `merge=union` line gets a later
`merge=text` line, a driver git already resolves is left alone, CRLF and bytes stay.
Split out of `test_gitattributes_union_selfheal.py` to stay within the size limit."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

import _reconcile_helpers as h  # noqa: E402
from lib import gitattributes_selfheal as gsh  # noqa: E402
from lib import gitattributes_union as gu  # noqa: E402
from lib.churn_merge import EVENTS_LOG  # noqa: E402
from test_gitattributes_union_selfheal import _seed_managed_repo  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC147")

def test_self_heal_keeps_crlf_gitattributes_and_only_appends(git_origin_repo):
    work, _ = git_origin_repo
    old = (
        f"{EVENTS_LOG} merge=union\r\n.shipwright/triage.jsonl merge=union\r\n"
        + "".join(f"{p} merge=union\r\n" for p in gu.CURATED_DOC_TEXT_PATHS)
        + f"{gu.NON_TEXT_PATHS[0]} -text -diff\r\n"
    )
    _seed_managed_repo(work, gitattributes="")
    (work / ".gitattributes").write_bytes(old.encode("utf-8"))
    h.git(work, "add", "-A")
    h.git(work, "commit", "-m", "crlf attributes")

    res = gsh.self_heal_gitattributes(work, allow_ci=True)

    assert res.status == "committed", res
    raw = (work / ".gitattributes").read_bytes()
    assert raw.startswith(old.encode("utf-8"))  # old lines byte-identical
    assert raw.count(b"\r\n") == raw.count(b"\n")  # no mixed EOLs


def test_self_heal_leaves_a_glob_rule_with_another_driver_alone(git_origin_repo):
    work, _ = git_origin_repo
    old = (
        f"{EVENTS_LOG} merge=union\n.shipwright/triage.jsonl merge=union\n"
        + "".join(f"{p} merge=union\n" for p in gu.CURATED_DOC_TEXT_PATHS)
        + ".shipwright/agent_docs/*.md merge=ours\n"
        + f"{gu.NON_TEXT_PATHS[0]} -text -diff\n"
    )
    _seed_managed_repo(work, gitattributes=old)
    # the glob line comes AFTER the exact union lines, so git resolves `ours` for the docs
    res = gsh.self_heal_gitattributes(work, allow_ci=True)
    assert (res.status, res.added) == ("no_change", []), res


def test_self_heal_repairs_a_deliberate_union_again_and_then_stays_stable(git_origin_repo):
    work, _ = git_origin_repo
    base = gu.merge_into(None)[0]
    _seed_managed_repo(work, gitattributes=base + f"{gu.CURATED_DOC_TEXT_PATHS[0]} merge=union\n")
    first = gsh.self_heal_gitattributes(work, allow_ci=True)
    assert first.status == "committed" and first.added == [gu.CURATED_DOC_TEXT_PATHS[0]], first
    assert gsh.self_heal_gitattributes(work, allow_ci=True).status == "no_change"


def test_self_heal_appends_text_lines_to_a_project_with_the_old_union_lines(git_origin_repo):
    work, _ = git_origin_repo
    old = (
        f"{EVENTS_LOG} merge=union\n.shipwright/triage.jsonl merge=union\n"
        + "".join(f"{p} merge=union\n" for p in gu.CURATED_DOC_TEXT_PATHS)
        + f"{gu.NON_TEXT_PATHS[0]} -text -diff\n"
    )
    _seed_managed_repo(work, gitattributes=old)

    res = gsh.self_heal_gitattributes(work, allow_ci=True)

    assert res.status == "committed", res
    assert res.added == list(gu.CURATED_DOC_TEXT_PATHS)
    for doc in gu.CURATED_DOC_TEXT_PATHS:
        probe = h.git(work, "check-attr", "merge", "--", doc).stdout.strip()
        assert probe.endswith("merge: text"), probe
    assert gsh.self_heal_gitattributes(work, allow_ci=True).status == "no_change"
