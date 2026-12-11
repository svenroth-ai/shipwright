"""Run the pilot's status step using only local GitHub and process fixtures."""

import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest
import yaml

from scripts.test_hygiene import is_ci

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
HEAD = "1" * 40
BASE = "2" * 40
OLD = "3" * 40


@pytest.fixture
def pilot():
    return yaml.safe_load((WORKFLOWS / "visual-review.yml").read_text(encoding="utf-8"))


@pytest.mark.covers("FR-01.11/AC161")
def test_pilot_uses_the_read_only_pr_workflow_as_a_signal(pilot):
    upstream = yaml.safe_load((WORKFLOWS / "pr-review.yml").read_text(encoding="utf-8"))
    assert pilot[True] == {"workflow_run": {"workflows": [upstream["name"]], "types": ["completed"]}}
    assert upstream["permissions"] == {"contents": "read"}
    job = pilot["jobs"]["validate"]
    assert job["if"] == "github.event.workflow_run.event == 'pull_request'"
    assert job["permissions"] == {"contents": "read", "pull-requests": "read", "statuses": "write"}
    checkout, *other_steps = job["steps"]
    assert checkout["with"]["ref"] == "${{ github.sha }}"
    assert checkout["with"]["persist-credentials"] is False
    assert not any("download-artifact" in step.get("uses", "") for step in other_steps)
    assert other_steps[-1]["env"]["HEAD_SHA"] == "${{ github.event.workflow_run.head_sha }}"


@pytest.mark.covers("FR-01.11/AC159", "FR-01.11/AC161")
@pytest.mark.parametrize(("match", "fetched_base", "fetched_head", "rc", "expected"), [
    ("one", BASE, HEAD, 0, "success"),
    ("one", BASE, HEAD, 10, "evidence"),
    ("one", BASE, HEAD, 1, "tool"),
    ("one", BASE, OLD, 0, "fetch"),
    ("one", OLD, HEAD, 0, "success"),
    ("stale", BASE, HEAD, 0, "skip"),
    ("ambiguous", BASE, HEAD, 0, "refuse"),
    ("api-error", BASE, HEAD, 0, "refuse"),
])
def test_pilot_shell_resolves_and_checks_the_current_head(pilot, tmp_path, match, fetched_base, fetched_head, rc, expected):
    bash = shutil.which("bash")
    if os.name == "nt":
        # Windows can resolve bash.exe to the WSL launcher instead of Git Bash.
        git = shutil.which("git")
        git_bash = Path(git).parent.parent / "bin" / "bash.exe" if git else None
        bash = str(git_bash) if git_bash and git_bash.is_file() else None
    jq = shutil.which("jq")
    if not bash or not jq:
        if is_ci():
            pytest.fail("Pilot workflow test requires bash and jq")
        pytest.skip("Pilot workflow test requires bash and jq")
    item = {"number": 42, "state": "open", "head": {"sha": HEAD}, "base": {"ref": "main", "sha": BASE}}
    entries = {"one": [[item]], "stale": [[{**item, "head": {"sha": OLD}}]],
               "ambiguous": [[item], [{**item, "number": 43}]], "api-error": []}[match]
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
    env.update(REPO="example/fixture", HEAD_SHA=HEAD, FETCHED_BASE=fetched_base, FETCHED_HEAD=fetched_head,
               API_MATCH=json.dumps(entries), API_ERROR=str(int(match == "api-error")),
               TEST_JQ=Path(jq).as_posix(), VERIFIER_RC=str(rc), GH_TOKEN="fixture-token")
    stubs = r'''
export PATH=/nonexistent
jq() { "$TEST_JQ" "$@"; }
gh() {
  [[ "$GH_TOKEN" == fixture-token ]] || return 99
  if [[ "$*" == 'api --paginate --slurp repos/example/fixture/pulls?state=open&base=main&per_page=100' ]]; then
    [[ "$API_ERROR" == 0 ]] || return 3
    printf '%s\n' "$API_MATCH"
  else
    printf 'status:%s\n' "$*"
  fi
}
git() {
  [[ ! -v GH_TOKEN ]] || return 99
  case "$*" in
    'fetch --no-tags origin refs/pull/42/head') fetched=$FETCHED_HEAD ;;
    'rev-parse FETCH_HEAD') printf '%s\n' "$fetched" ;;
    'fetch --no-tags origin refs/heads/main') [[ "${fetched:-}" == "$HEAD_SHA" ]] && fetched=$FETCHED_BASE ;;
    'rev-parse --verify FETCH_HEAD^{commit}') printf '%s\n' "$fetched" ;;
    *) return 99 ;;
  esac
}
uv() {
  [[ ! -v GH_TOKEN ]] || return 99
  [[ "$*" == "run --no-project --python 3.11 python shared/scripts/tools/visual_review_host.py --project-root . --base $FETCHED_BASE --head $HEAD_SHA" ]] || return 99
  printf 'verifier\n'
  return "$VERIFIER_RC"
}
'''
    shell = pilot["jobs"]["validate"]["steps"][-1]["run"]
    proc = subprocess.run([bash, "--noprofile", "--norc", "-c", stubs + shell], cwd=tmp_path, env=env,
                          text=True, capture_output=True, timeout=20)
    assert proc.returncode == (0 if expected in {"success", "skip"} else 1), proc.stderr
    if expected in {"skip", "refuse"}:
        assert "status:" not in proc.stdout and "verifier" not in proc.stdout
        return
    assert f"repos/example/fixture/statuses/{HEAD}" in proc.stdout
    assert "context=Shipwright Visual Review" in proc.stdout
    assert ("verifier\n" in proc.stdout) == (expected != "fetch")
    descriptions = {"success": "Visual receipt validated or no surface change detected",
                    "evidence": "Required visual evidence missing, stale or not approved",
                    "tool": "Visual review verifier failed; inspect the workflow logs",
                    "fetch": "Visual review check could not validate this head"}
    assert descriptions[expected] in proc.stdout
    assert f"state={'success' if expected == 'success' else 'failure'}" in proc.stdout
