"""A test removal is merged by campaign step 3g only (campaign dfp-binding, G13): delivery never arms its branch, and a refusal there ends in a state the
held-merge reconciliation never turns into ``merged``."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.append(str(Path(__file__).resolve().parent))   # appended: shared/tests/tools must not outrank shared/scripts/tools

from _pr_delivery_fakes import BASE, REPO, _Host, _open_pr, _watcher  # noqa: E402
from lib import held_merge_reconciliation as hmr  # noqa: E402
from tools.deliver_pr import EXIT_REFUSED, deliver  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC121")
REFS = REPO_ROOT / "plugins" / "shipwright-iterate" / "skills" / "iterate" / "references"


def _deliver(branch: str, env: dict, *, arm: bool = True):
    host = _Host(preflight=_open_pr(head=branch))
    watch = _watcher({"status": "merged"})
    result = deliver("https://github.com/o/r/pull/7", project_root=Path("wt"), run_id="iterate-2026-12-07-wt-t-01-x", head_branch=branch,
                     base_branch=BASE, repo=REPO, env=env, host=host, watch=watch, arm=arm)
    return result, host, watch


@pytest.mark.parametrize("branch", ["iterate/campaign-dfp-grade--Wt-T-01", "iterate/campaign-dfp-grade--Wt-T-12-a2", "iterate/campaign-dfp-grade-Wt-T-01", "iterate/campaign-dfp-grade-Wt-T-01-drop-old-test"])
@pytest.mark.parametrize("env, arm", [({}, True), ({"SHIPWRIGHT_ITERATE_AUTOMERGE": "1"}, True), ({}, False)])
def test_a_removal_branch_is_never_armed_or_merged(branch, env, arm):
    result, host, watch = _deliver(branch, env, arm=arm)
    assert result["exit_code"] == EXIT_REFUSED and "step 3g" in result["reason"], result
    assert "arm" not in host.calls and not any(c.startswith("merge ") for c in host.calls) and watch.seen == []


def test_where_the_campaign_already_defers_nothing_is_armed_and_the_merge_is_watched():
    result, host, _watch = _deliver("iterate/campaign-dfp-grade--Wt-T-01", {"SHIPWRIGHT_ITERATE_AUTOMERGE": "0"})
    assert "arm" not in host.calls and result["status"] == "merged", result


@pytest.mark.parametrize("branch", ["iterate/campaign-dfp-grade--Ww-W-01", "iterate/campaign-dfp-grade--T0", "iterate/fix-wt-t-01-name"])
def test_any_other_branch_is_armed_as_before(branch):
    _result, host, _watch = _deliver(branch, {})
    assert "arm" in host.calls


def test_a_refused_removal_is_never_reconciled_to_merged():
    state = {"units": [{"id": "Wt-T-01", "status": "held", "reason_code": hmr.REMOVAL_REFUSED_REASON_CODE, "branch": "b"}]}
    assert hmr.REMOVAL_REFUSED_REASON_CODE not in hmr.RECONCILABLE_REASON_CODES and hmr.find_reconcilable_held(state) == []


def test_step_3g_closes_the_pull_request_holds_the_unit_and_stops():
    text = (REFS / "campaign-mode.md").read_text(encoding="utf-8")
    line = next(x for x in text.splitlines() if "--merge-tree" in x)
    assert "<" not in line   # no free-text placeholder: every value is one the orchestrator holds
    for word in ('--run-id "{run_id}"', 'gh pr close "$pr_url"', f"--reason-code {hmr.REMOVAL_REFUSED_REASON_CODE}", "--status held", "STRICT-STOP; }"):
        assert word in line, word
    assert line.index("gh pr close") < line.index("--status held") < line.rindex("STRICT-STOP")
    assert text.index(line) < text.index('gh pr merge "$pr_url" --squash')
    hold = (REFS / "campaign-step-gate-hold.md").read_text(encoding="utf-8")
    assert "--status pending" in hold and "original `Run-ID`" not in hold
