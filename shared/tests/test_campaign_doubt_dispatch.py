"""Exercise the pinned Stage-3 decision at the campaign dispatch boundary."""

import json
import subprocess

import pytest

from _campaign_prose_harness import CAMPAIGN_DOC
from _review_cli_harness import RUN_ID
from bash import bash
from test_review_round_history import _git
from test_review_round_history import project as project  # noqa: F401
from tools.review_attested import main


@pytest.mark.covers("FR-01.29/AC46")
@pytest.mark.parametrize(("lines", "fires"), [(100, "0"), (101, "1")])
def test_3f_bis_size_decision_for_docs_only_dispatch(project, lines, fires, capsys):
    guide = project / "docs/guide.md"
    guide.parent.mkdir()
    guide.write_text("Guide\n" * (lines - 6), encoding="utf-8")
    _git(project, "add", "docs/guide.md")
    _git(project, "commit", "-qm", "Extend the guide")
    head = _git(project, "rev-parse", "HEAD")
    assert len(_git(project, "diff", "HEAD^", head).splitlines()) == lines
    scratch = project / ".shipwright/runs/loop/unit"
    scratch.mkdir(parents=True)
    args = ["--project-root", str(project), "--run-id", RUN_ID, "--head", head, "--diff-lines", str(lines)]
    assert main([*args, "--check-candidates"]) == 0
    required = json.loads(capsys.readouterr().out)["doubt_required"]
    doc = CAMPAIGN_DOC.read_text(encoding="utf-8")
    assert 'jq -r .doubt_required <<<"$decision" > "$run_dir/doubt_required"' in doc
    (scratch / "doubt_required").write_text(str(required).lower(), encoding="utf-8")
    prefix = 'case "$(cat "$run_dir/doubt_required")"'
    gate = next(line.strip() for line in doc.splitlines() if line.lstrip().startswith(prefix))
    script = f'run_dir=.shipwright/runs/loop/unit; {gate}; printf %s "$doubt_fires"'
    actual = subprocess.run([bash(), "-c", script], cwd=project, check=True, capture_output=True, text=True, timeout=30)
    assert actual.stdout == fires
