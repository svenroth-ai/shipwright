"""The test-group matrix's satellite jobs in ci.yml (iterate-2026-11-29-ci-parallel-groups).

`Tests (shared)` / `Tests (plugins + integration + replay)` keep the old check names as
fail-closed aggregators over the plan + matrix; `Known-broken tests` is report-only. The
matrix and gather job themselves are pinned in test_ci_parallel_jobs.py.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

CI = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml"
SHARED, MAIN, PLAN, GROUPS, BROKEN = "tests-shared", "tests-main", "test-plan", "test-groups", "known-broken-tests"
AGG_STEP = "Every test group finished green (fail-closed on needs)"
GATHER = "python-checks"


def _jobs() -> dict:
    return yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]


def _steps(job: str) -> list[dict]:
    return _jobs()[job]["steps"]


def _step(job: str, name: str) -> dict:
    for s in _steps(job):
        if s.get("name") == name:
            return s
    raise AssertionError(f"{job}: step {name!r} not found")


def _order(job: str) -> dict[str, int]:
    return {s["name"]: i for i, s in enumerate(_steps(job)) if s.get("name")}


def _runs_tests(job: dict) -> bool:
    """Same detector as test_ci_parallel_jobs.py: by command, `--with pytest[-x]` is provisioning."""
    for st in job.get("steps", []):
        body = re.sub(r"--with[ =]\"?pytest[\w-]*\"?", "", str(st.get("run", "")))
        if "pytest" in body or "events_replay_gate" in body or "ci_test_groups.py run" in body \
                or "ci_test_groups.py known-broken" in body:
            return True
    return False


def _need_bash_and_jq():
    bash = shutil.which("bash")
    if bash and shutil.which("jq") and subprocess.run(
        [bash, "-c", "command -v jq"], capture_output=True, timeout=30
    ).returncode == 0:
        return
    if os.environ.get("CI", "").lower() in ("true", "1"):
        raise AssertionError("bash and jq are required in CI to exercise the aggregator step")
    pytest.skip("bash/jq not available locally")


@pytest.mark.covers("FR-01.17/AC08")
@pytest.mark.parametrize("job_id", [SHARED, MAIN])
def test_the_old_check_names_survive_as_fail_closed_aggregators(job_id):
    job = _jobs()[job_id]
    assert job["needs"] == [PLAN, GROUPS] and job["if"] == "always()"
    assert not _runs_tests(job), "an aggregator only reads results"
    step = _step(job_id, AGG_STEP)
    assert step["env"]["NEEDS"] == "${{ toJSON(needs) }}"
    assert 'length > 0 and all(.[]; .result == "success")' in step["run"]


@pytest.mark.covers("FR-01.17/AC08")
@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped"])
def test_an_aggregator_fails_on_any_non_success_leg(result):
    _need_bash_and_jq()
    for job_id in (SHARED, MAIN):
        proc = subprocess.run(
            ["bash", "-c", _step(job_id, AGG_STEP)["run"]],
            env={**os.environ, "NEEDS": json.dumps({PLAN: {"result": "success"}, GROUPS: {"result": result}})},
            capture_output=True, text=True, timeout=60,
        )
        assert proc.returncode != 0 and f"{GROUPS}: {result}" in proc.stdout, (job_id, proc.stdout)


@pytest.mark.covers("FR-01.17/AC08")
def test_the_known_broken_job_can_neither_block_nor_feed_evidence():
    """Report-only: nothing needs it, it uploads nothing, and its one test step is the only
    continue-on-error step (allow-listed in lib/ci_gate_allowlist.py)."""
    for job_id, job in _jobs().items():
        assert BROKEN not in (job.get("needs") or []), job_id
    steps = _steps(BROKEN)
    assert not any("upload-artifact" in str(s.get("uses", "")) for s in steps)
    loose = [s["name"] for s in steps if s.get("continue-on-error")]
    assert loose == ["Run known-broken tests (report only)"]


# ---------------------------------------------------------------- AC7 setup

@pytest.mark.covers("FR-01.17/AC02")
def test_scanners_install_once_where_the_plugin_tests_run_and_lint_once_in_the_gather_job():
    names = [s.get("name") for job in _jobs().values() for s in job["steps"]]
    for n in ("Install Semgrep", "Install Trivy", "Install Gitleaks"):
        assert names.count(n) == 1, n
        assert n in _order(GROUPS), "the security plugin's smoke tests need the scanners on PATH"
        assert _step(GROUPS, n)["if"] == "matrix.scanners", "only the leg the map marks installs them"
    assert names.count("Lint (ruff)") == 1 and "Lint (ruff)" in _order(GATHER)


@pytest.mark.covers("FR-01.17/AC02")
def test_a_job_with_needs_runs_no_tests():
    """A job with `needs` does not start before its needs finish, so any test left in it runs AFTER
    the parallel tiers instead of beside them (the original shape of this change did exactly that and
    was slower than before). The gather job must only lint, collect and gate - judged by the commands
    its steps run, so renaming a step cannot smuggle a test back in."""
    for job_id, job in _jobs().items():
        needs = job.get("needs") or []
        if job_id == GROUPS:
            assert needs == [PLAN] and not _runs_tests(_jobs()[PLAN]), "the matrix waits only for its plan"
            continue
        if needs:
            assert not _runs_tests(job), f"{job_id} has `needs` but runs tests: they would start after the test jobs"


@pytest.mark.covers("FR-01.17/AC02")
def test_the_plugin_loop_and_the_coverage_set_tool_select_plugins_the_same_way():
    """The runner and check_ci_coverage_data_set both derive coverage files from the same map
    (lib.ci_groups), so the matrix step must hand the runner the map's group and shard - via env,
    never interpolated into the shell - and the gathered .cov-data/ dir."""
    step = _step(GROUPS, "Run test group")
    assert step["env"] == {"GROUP": "${{ matrix.group }}", "SHARD": "${{ matrix.shard }}"}
    assert "${{" not in step["run"]
    assert 'ci_test_groups.py run --group "$GROUP" --shard "$SHARD"' in step["run"]
    assert "--plan .ci-junit/plan.json --cov-dir .cov-data" in step["run"]


@pytest.mark.covers("FR-01.17/AC02")
def test_the_test_jobs_have_no_needs_so_they_start_together():
    assert not _jobs()[PLAN].get("needs") and not _jobs()[BROKEN].get("needs")
    assert _jobs()[GROUPS]["needs"] == [PLAN], "every leg starts together, right after the plan"


@pytest.mark.covers("FR-01.17/AC02")
def test_the_shared_job_prepares_its_coverage_dir_before_first_use():
    order = _order(GROUPS)
    assert order["Prepare coverage data dir"] < order["Run test group"]
    prep = _step(GROUPS, "Prepare coverage data dir")["run"]
    assert "rm -rf .cov-data" in prep and "mkdir -p .cov-data" in prep


@pytest.mark.covers("FR-01.17/AC02")
def test_all_jobs_share_one_pinned_setup_sequence():
    def setup(job):
        steps = _steps(job)
        checkout = steps[0]
        assert checkout["uses"].startswith("actions/checkout@")
        assert checkout["with"]["fetch-depth"] == 0
        return [checkout["uses"]] + [s["uses"] if "uses" in s else s["run"] for s in steps[1:4]]

    assert setup(PLAN) == setup(GROUPS) == setup(BROKEN) == setup(GATHER)
    assert "uv python install 3.11" in setup(GATHER)
