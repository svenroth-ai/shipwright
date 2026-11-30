"""AC2 parity guard — the F0 runner and ci.yml must select the SAME test units.

CI deliberately stays SERIAL (it is the independent cross-check that would catch a
parallel-only false green — see references/F0.md). That only works while both sides
run the same units. This guard fails if ci.yml stops using the selection rule the
runner re-implements, forcing a conscious re-sync instead of silent drift.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.tools.suite_units import (
    INTEGRATION_DIR,
    PYTHON_VERSION,
    SHARED_TEST_DIRS,
    discover_units,
)

_REPO_ROOT = Path(__file__).resolve().parents[4]
_CI = _REPO_ROOT / ".github" / "workflows" / "ci.yml"

pytestmark = pytest.mark.skipif(not _CI.is_file(), reason="ci.yml not present (not the monorepo)")


@pytest.fixture(scope="module")
def ci_text() -> str:
    return _CI.read_text(encoding="utf-8")


# Since iterate-2026-11-29-ci-parallel-groups ci.yml carries no per-tier pytest loop: every
# root runs through `ci_test_groups.py run`, one root per process, from the `suite.ci_groups`
# map. Parity is therefore pinned on the map + the runner's argv, not on loop text.

def _ci_groups():
    from scripts.lib import ci_groups as cg

    return cg, cg.load(_REPO_ROOT)


def _runner():
    import importlib.util

    path = _REPO_ROOT / "shared" / "scripts" / "tools" / "ci_test_groups.py"
    spec = importlib.util.spec_from_file_location("_parity_ci_test_groups", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_parity_ci_test_groups"] = mod  # register before exec (ADR-045)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.covers("FR-01.17/AC08")
def test_every_f0_unit_is_a_root_of_one_ci_group(ci_text):
    """Every F0 unit (plugins/*/ having pyproject.toml AND tests/, the shared dirs,
    integration-tests) is a root of exactly one CI group, and ci.yml runs the groups."""
    cg, cfg = _ci_groups()
    mapped = cfg.root_to_group()
    for unit in discover_units(_REPO_ROOT):
        root = unit.target if unit.cwd == "." else f"{unit.cwd}/{unit.target}"
        assert root in mapped, f"F0 unit {unit.id} ({root}) is in no CI test group"
    assert "ci_test_groups.py run" in ci_text


@pytest.mark.covers("FR-01.11/AC09")
def test_ci_still_runs_the_same_shared_dirs(ci_text):
    """AC09: the shared build service runs the same units serially, as an
    independent cross-check - each shared dir is a root of the CI map."""
    cg, cfg = _ci_groups()
    mapped = cfg.root_to_group()
    assert all(d in mapped for d in SHARED_TEST_DIRS), \
        "the CI map no longer runs exactly the shared test dirs - F0/CI selection drifted"


@pytest.mark.covers("FR-01.17/AC08")
def test_ci_still_runs_integration_tests(ci_text):
    cg, cfg = _ci_groups()
    assert INTEGRATION_DIR in cfg.root_to_group(), \
        "the CI map no longer runs integration-tests - F0/CI selection drifted"


@pytest.mark.covers("FR-01.17/AC08")
def test_ci_keeps_the_shared_marker_expression(ci_text):
    """Same selection on both sides (AC3) - CI restates `not slow` because a CLI
    -m replaces the pyproject default. Checked on the argv the runner really builds."""
    runner = _runner()
    for d in SHARED_TEST_DIRS:
        argv, _ = runner.build_pytest(_REPO_ROOT, d, [], marker=runner.plan_root(
            _REPO_ROOT, _REPO_ROOT / d, _REPO_ROOT, 0).marker_expr, junit=None, cov_file=None)
        i = argv.index("-m")
        assert argv[i + 1] == "not slow and not cross_plugin", (d, argv)


def test_ci_stays_SERIAL(ci_text):
    """The load-bearing guard, not a style rule.

    F0's honest claim is that it only removes false STOPs — it does NOT prove serial
    equivalence for units that PASSED. The one thing that would catch a parallel-only
    false green is CI running the same units SERIALLY. Parallelising ci.yml would delete
    that cross-check while every other test in this repo stayed green. So: no xdist in
    CI's test steps, enforced.
    """
    for forbidden in ("--numprocesses", "pytest-xdist", "-n auto", "-p xdist"):
        assert forbidden not in ci_text, (
            f"ci.yml uses {forbidden!r}: CI must stay SERIAL — it is the independent "
            "cross-check for a parallel-only false green (see references/F0.md)."
        )


def _ci_surfaces() -> list[Path]:
    """Every file that can run this repo's Python in CI. `*.y*ml` because GitHub
    accepts both spellings, and composite actions because they are CI too."""
    return sorted([*(_REPO_ROOT / ".github" / "workflows").glob("*.y*ml"),
                   *(_REPO_ROOT / ".github" / "actions").glob("*/action.y*ml")])


def _executable(text: str) -> str:
    """Workflow text with comments removed — a DECLARATION must be live to count.

    Raised by external review: `# uv python install 3.11` sitting above an active
    unpinned `uv run` satisfied both guards, so commenting out CI's pin passed the very
    tests that exist to catch it. `#` is a comment in YAML and in shell alike when it
    starts a line or follows whitespace.

    Used ONLY for "does this surface DECLARE the pin". The opposite question — "does it
    RUN Python" — deliberately reads the RAW text, because each direction has to fail
    safe: over-detecting a run demands a declaration (loud), while under-detecting one
    would excuse a surface from declaring anything (quiet).
    """
    return "\n".join(re.sub(r"(?:(?<=\s)|^)#.*$", "", ln) for ln in text.splitlines())


def test_every_ci_surface_that_runs_python_declares_the_interpreter():
    """Absence must not read as agreement — raised by external review (GPT).

    The sibling test compares the versions that ARE declared, so it is blind to a
    surface that runs this repo's Python and declares nothing: that one resolves an
    ambient interpreter, which is precisely the defect this run closes, relocated from
    F0 into CI.

    Scope is `uv run` / `pytest`, i.e. executing THIS repo's code. A `uvx <tool>` call
    is deliberately exempt: it runs a pinned third-party tool whose own interpreter
    never judges the repo's behaviour (`.github/actions/diff-coverage-gate/action.yml`
    runs `uvx diff-cover` and is the current, intended example). Stating the exemption
    beats a silent skip — a guard that goes quiet is how this defect survived.
    """
    offenders = []
    for wf in _ci_surfaces():
        raw = wf.read_text(encoding="utf-8")
        # RAW to detect running Python (over-detecting only demands a declaration);
        # comment-stripped to detect the declaration (a commented pin is not a pin).
        if re.search(r"\buv run\b|\bpytest\b", raw) and "uv python install" not in _executable(raw):
            offenders.append(wf.name)
    assert not offenders, (
        f"{offenders} run this repo's Python but declare no interpreter, so CI resolves "
        f"an ambient one while F0 is pinned to {PYTHON_VERSION} — the same F0/CI split "
        "this guard exists to prevent, with the two sides swapped")


def test_runner_pins_the_interpreter_every_workflow_installs():
    """AC5 — the axis this guard was MISSING, and the reason the defect could exist.

    The four guards above pin WHICH units run and that CI stays serial; none pinned
    the INTERPRETER. Measured on `main` @ 6d2b2013: F0 ran the plugin units on
    3.13.13/3.12.13 while every workflow ran 3.11.15, so F0 could green a branch CI
    then rejected — with all four parity tests passing. Asserted across every CI
    surface, not just ci.yml: one interpreter fact for the repo, one owner.

    The token is captured WHOLE (`\\S+`) rather than matched as `\\d+\\.\\d+`, because a
    narrow pattern does not fail on a form it cannot parse — it silently skips it, and
    the other workflows keep the result non-empty. A quoted `"3.12"` or a
    `${{ matrix.python }}` would then read as full parity. A guard whose failure mode
    is going quiet is the exact shape that let this defect live behind four green tests.
    """
    found = {}
    for wf in _ci_surfaces():
        # Comment-stripped: a commented-out install must not read as a live pin.
        for token in re.findall(r"uv python install +(\S+)", _executable(wf.read_text(encoding="utf-8"))):
            found.setdefault(token, []).append(wf.name)
    assert found, "no CI surface installs an interpreter any more — F0/CI parity is unguarded"
    # `3.11` or any `3.11.x`: the patch level floats on BOTH sides by design (see
    # PYTHON_VERSION). Anything else - another minor, a quoted literal, an expression -
    # is a disagreement or an unparseable pin, and both must be loud.
    bad = {t: sorted(w) for t, w in found.items()
           if t != PYTHON_VERSION and not t.startswith(f"{PYTHON_VERSION}.")}
    assert not bad, (
        f"the F0 runner pins Python {PYTHON_VERSION} but CI installs {bad} — F0 would "
        "certify a branch on one interpreter while CI judges it on another (an "
        "unparseable token here is a disagreement too: it cannot be shown to agree)")


def test_every_tracked_version_file_agrees_with_the_runner_pin():
    """AC6 — 15 copies of one fact must not become 15 facts.

    A `.python-version` disagreeing with the argv pin is worse than none: `uv run`
    inside that directory would resolve one interpreter while F0 forces another.
    """
    root = _REPO_ROOT / ".python-version"
    # Asserted, not filtered: an `if is_file()` skip would let the ROOT file be deleted
    # while the 14 plugin files kept the check non-empty and green — AC3's guarantee
    # would then be exactly as deletable as AC4's was before this run.
    assert root.is_file(), (
        "the repo-root .python-version is gone: every bare root-level `uv run` (hooks, "
        f"finalization tools, `uv sync`) is back on ambient state instead of {PYTHON_VERSION}")
    files = [root, *sorted(_REPO_ROOT.glob("plugins/*/.python-version"))]
    disagreeing = {str(f.relative_to(_REPO_ROOT)): v for f in files
                   if (v := f.read_text(encoding="utf-8").strip()) != PYTHON_VERSION}
    assert not disagreeing, f"version files disagree with the pin {PYTHON_VERSION}: {disagreeing}"


def test_every_plugin_ci_runs_carries_its_own_version_file():
    """Reverse drift direction: a NEW plugin must not silently reopen the gap.

    A root `.python-version` does not reach a plugin directory — each carries its own
    `pyproject.toml`, so it is its own uv project and discovery stops there (measured:
    with `3.11` at the root, `plugins/shipwright-adopt` still built 3.12.13). So the
    hand-run `cd plugins/<name> && uv run pytest tests/` that CLAUDE.md documents needs
    a file per plugin, or it resolves whatever the machine happens to offer.
    """
    missing = sorted(
        p.name for p in (_REPO_ROOT / "plugins").iterdir()
        if (p / "pyproject.toml").is_file() and (p / "tests").is_dir()
        and not (p / ".python-version").is_file())
    assert not missing, (
        f"plugins without a .python-version: {missing} — `cd plugins/<name> && uv run "
        f"pytest tests/` there resolves an ambient interpreter, not the {PYTHON_VERSION} "
        "CI judges the push with")


def test_runner_discovers_every_plugin_ci_would_run():
    """Forward direction: no plugin with tests is missing from the runner's units."""
    discovered = {u.id for u in discover_units(_REPO_ROOT)}
    expected = {
        p.name for p in (_REPO_ROOT / "plugins").iterdir()
        if (p / "pyproject.toml").is_file() and (p / "tests").is_dir()
    }
    assert expected <= discovered
    assert expected, "no plugin units discovered — the glob is broken"


# --------------------------------------------------------------------------- #
# Diff-coverage parity (iterate-2026-08-01-f0-diff-coverage-gate)
# --------------------------------------------------------------------------- #
_ACTION = _REPO_ROOT / ".github" / "actions" / "diff-coverage-gate" / "action.yml"


def _action_default(field: str) -> str:
    """The `default:` under an input in the composite action, read as text.

    Text rather than a YAML parse on purpose: this file must fail when the action
    changes shape, not silently return None and green the comparison.
    """
    text = _ACTION.read_text(encoding="utf-8")
    block = text.split(f"\n  {field}:", 1)
    assert len(block) == 2, f"{_ACTION.name} no longer declares an input {field!r}"
    m = re.search(r"^\s+default:\s*'?\"?([^'\"\n]+)'?\"?\s*$", block[1], re.M)
    assert m, f"input {field!r} in {_ACTION.name} declares no default"
    return m.group(1).strip()


@pytest.mark.skipif(not _ACTION.is_file(), reason="composite action not present")
def test_local_gate_pins_the_same_diff_cover_as_ci():
    """AC-3. F0 and CI must run the SAME gate, or the local mirror is theatre: an
    unpinned or differently-pinned diff-cover can disagree on flags and exit codes,
    which is precisely the disagreement this mirror exists to remove."""
    from scripts.tools.suite_coverage import DIFF_COVER_VERSION

    assert DIFF_COVER_VERSION == _action_default("diff-cover-version"), (
        "the F0 gate and .github/actions/diff-coverage-gate pin different "
        "diff-cover versions — F0 would certify a diff CI then rejects")


@pytest.mark.skipif(not _ACTION.is_file(), reason="composite action not present")
def test_local_gate_uses_the_same_threshold_as_ci():
    from scripts.tools.suite_coverage import FAIL_UNDER

    assert f"{FAIL_UNDER:g}" == _action_default("fail-under"), (
        "the F0 gate and the CI action disagree on the coverage threshold")


@pytest.mark.skipif(not _ACTION.is_file(), reason="composite action not present")
def test_local_gate_uses_the_same_compare_branch_as_ci():
    from scripts.tools.suite_coverage import _FALLBACK_BRANCH

    assert _FALLBACK_BRANCH == _action_default("compare-branch"), (
        "the F0 gate and the CI action disagree on the merge-base ref")


def test_the_documented_scratch_directory_is_actually_ignored():
    lines = (_REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "/.scratch/" in lines


@pytest.mark.skipif(not _ACTION.is_file(), reason="composite action not present")
def test_the_local_gate_command_matches_the_action_command():
    """Pin the COMMAND SHAPE, not just the constants.

    diff-cover takes its coverage files POSITIONALLY (`coverage_files [...]`), so
    the ordering is semantic, not cosmetic: the action passes the XML immediately
    after the pinned tool and the flags after that. Asserting only that each flag
    exists somewhere would accept a reordering that made the local gate measure
    something else, which is why the positions are asserted too.
    """
    from scripts.tools.suite_coverage import COVERAGE_XML, gate_argv

    argv = gate_argv("origin/main", diff_file="worktree.diff")
    body = _ACTION.read_text(encoding="utf-8")
    assert 'uvx "diff-cover@${INPUT_DIFF_COVER_VERSION}"' in body, \
        "the action no longer invokes a pinned uvx diff-cover — re-sync gate_argv"
    assert argv[0] == "uvx" and argv[1].startswith("diff-cover@")
    assert argv[2] == COVERAGE_XML, \
        "the coverage file is positional in diff-cover; it must follow the tool"
    for i, flag in enumerate(("--compare-branch=", "--fail-under="), start=3):
        assert flag in body, f"the action no longer passes {flag}"
        assert argv[i].startswith(flag), f"argv[{i}] is {argv[i]!r}, expected {flag}"
    assert argv[5] == "--diff-file=worktree.diff", (
        "the ONE deliberate divergence from the action, and it must stay deliberate: "
        "F0's private-index diff makes committed and dirty changes one final snapshot")
    assert len(argv) == 6, f"gate_argv grew an unpinned argument: {argv}"


def test_ci_keeps_the_diff_coverage_gate_as_the_backstop(ci_text):
    """The local gate is an accelerated PRE-gate, not a replacement. CI keeps the
    three things a local run structurally cannot provide (a clean checkout, a
    pinned environment, a checker materialised from the PR's base), so deleting
    the CI step because "F0 covers it" would trade a 2 s check for that guarantee.
    """
    assert "./.github/actions/diff-coverage-gate" in ci_text, \
        "ci.yml no longer runs the diff-coverage gate — the F0 mirror is a " \
        "pre-gate and was never a substitute for it"
