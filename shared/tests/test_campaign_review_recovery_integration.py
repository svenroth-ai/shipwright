"""The real commands compose: ignored spec, bind, commit, review pass, candidate check."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))  # this file can be collected first

from _review_cli_harness import RUN_ID  # noqa: E402
from test_campaign_review_reentry import _candidate  # noqa: E402
from test_review_round_history import _git  # noqa: E402
from test_review_round_history import project as project  # noqa: E402,F401

pytestmark = pytest.mark.covers("FR-01.29/AC144")

TOOLS = Path(__file__).resolve().parents[1] / "scripts" / "tools"
SPEC = ".shipwright/planning/iterate/campaigns/demo/sub-iterates/C1-unit.md"


def _cli(tool, *args):
    done = subprocess.run([sys.executable, str(TOOLS / tool), *args], capture_output=True,
                          text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def test_a_unit_with_an_ignored_spec_is_bound_reviewed_and_cleared(project, tmp_path):
    (project / ".gitignore").write_text("/.shipwright/planning/iterate/campaigns/\n", encoding="utf-8")
    campaign = tmp_path / "campaign-wt"
    _git(project, "worktree", "add", "-q", "--detach", str(campaign))
    (campaign / SPEC).parent.mkdir(parents=True)
    (campaign / SPEC).write_text("# C1\nAssigned scope\n", encoding="utf-8")
    common = ("--project-root", str(project), "--run-id", RUN_ID)

    bound = json.loads(_cli("bind_campaign_review_spec.py", *common, "--spec-path", str(campaign / SPEC)))
    _git(project, "add", "-f", "--", bound["spec"], bound["path"])
    _git(project, "commit", "-qm", "Bind the unit specification")
    reviewed = _git(project, "rev-parse", "HEAD")
    reply = _candidate(project, "code", reviewed)
    reply.parent.mkdir(parents=True, exist_ok=True)
    reply.write_text(json.dumps({"review": [], "reviewed_commit": reviewed}), encoding="utf-8")
    _cli("record_review_pass.py", "record", *common, "--review-type", "code", "--status", "completed",
         "--verdict", "pass", "--reviewed-commit", reviewed, "--from", "code-reviewer", "--payload-file", str(reply))
    _git(project, "add", ".shipwright/planning/iterate")
    _git(project, "commit", "-qm", "Commit the review")

    _cli("review_attested.py", *common, "--head", _git(project, "rev-parse", "HEAD"), "--check-candidates")
