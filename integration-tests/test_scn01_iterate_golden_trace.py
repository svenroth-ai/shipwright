"""SCN-01 as an executable scenario: a one-sentence change goes through the iterate to a merged pull request.

"You ask for a change in one sentence, Shipwright sizes it and builds it test first, checks it against what you decided and
hands back a pull request with its impact record and evidence; once all checks are green the change is merged."

``_scn01_iterate.py`` drives the real iterate tools on a scratch project with a stubbed code host (no network, no real GitHub);
``_scn01_trace.py`` normalises what the run leaves behind. The golden trace ``golden/scn01_iterate.trace.json`` is committed;
regenerate it only on purpose: ``uv run integration-tests/_scn01_trace.py --regen``.
"""

from __future__ import annotations

import difflib
import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "testkit"))

import golden_trace as gt  # noqa: E402
from _scn01_iterate import STEPS, run_scenario  # noqa: E402
from _scn01_trace import GOLDEN, trace  # noqa: E402

pytestmark = pytest.mark.scenario("SCN-01")


BUDGET_SECONDS = 300  # the unit's budget: under 5 minutes per run, scratch setup included


def _timed(root):
    """One fresh run in its own scratch project: the run, its normalised trace and its wall seconds (a measurement, not part of the trace)."""
    start = time.perf_counter()
    run = run_scenario(root)
    return run, gt.dumps(trace(run)), time.perf_counter() - start


@pytest.fixture(scope="module")
def first(tmp_path_factory):
    return _timed(tmp_path_factory.mktemp("scn01-a") / "s")


def _step(run, name):
    return [s for s in run.steps if s.step == name]


@pytest.mark.covers("FR-01.11/AC106")
def test_the_change_is_built_test_first_checked_and_merged(first):
    run, _, _ = first
    seen = list(dict.fromkeys(s.step for s in run.steps))
    assert seen == list(STEPS), "every step of the scenario ran, in the order of the skill"
    red, green = _step(run, "red")[0], _step(run, "green")[0]
    assert red.exit_code in (1, 2) and green.exit_code == 0, "the test failed before the code and passes after it"
    subjects = [s.strip() for s in run.git("log", "--reverse", "--format=%s", "origin/main..iterate/dark-mode").splitlines()]
    assert subjects.index("docs: freeze the acceptance criterion of the dark mode toggle") < next(
        i for i, s in enumerate(subjects) if s.startswith("test:")) < next(i for i, s in enumerate(subjects) if s.startswith("feat: add"))
    assert [r for r in run.verifier if r[0] in ("FAIL", "WARN")] == [], "the F11 verifier has no error and no warning"
    assert _step(run, "verify")[0].exit_code == 0
    assert _step(run, "merge")[-1].output == {"status": "MERGED"}
    # a bare gh may be probed (--version, auth status: both harmless); a call that tried to ACT was refused with exit 4
    bare = run.scratch.stub_state / "unseamed.jsonl"
    acted = [json.loads(ln) for ln in bare.read_text(encoding="utf-8").splitlines() if ln.strip()] if bare.is_file() else []
    assert [c for c in acted if c.get("argv", [""])[:1] not in (["--version"], ["auth"])] == [], "no call reached a real gh"
    assert all(call["exit"] == 0 for call in run.scratch.gh_argv_log())
    # relationships the normalised trace hides (it replaces every SHA): the merge is pinned to the head the verifier saw,
    # and what landed on the host's main is exactly the verified tree
    merge = next(c["argv"] for c in run.scratch.gh_argv_log() if c["argv"][:2] == ["pr", "merge"])
    assert merge[merge.index("--match-head-commit") + 1] == run.head
    assert run.git("rev-parse", "main^{tree}", cwd=run.scratch.origin) == run.git("rev-parse", f"{run.head}^{{tree}}")


def _drift(golden, text):
    diff = "".join(list(difflib.unified_diff(golden.splitlines(True), text.splitlines(True), "golden", "this run"))[:60])
    return f"the SCN-01 trace drifted from the golden trace:\n{diff}"


@pytest.mark.covers("FR-01.11/AC107")
def test_three_independent_runs_leave_the_committed_golden_trace_within_budget(first, tmp_path):
    assert GOLDEN.is_file(), "no golden trace: uv run integration-tests/_scn01_trace.py --regen"
    golden = GOLDEN.read_text(encoding="utf-8")
    runs = [first, _timed(tmp_path / "b" / "s"), _timed(tmp_path / "c" / "s")]  # three scratch projects, none shared
    for _, text, seconds in runs:
        assert text == golden, _drift(golden, text)
        assert seconds < BUDGET_SECONDS, f"a run took {seconds:.0f} s, the budget is {BUDGET_SECONDS} s"
