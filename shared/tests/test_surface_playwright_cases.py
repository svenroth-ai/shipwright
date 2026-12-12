"""F11 counts staged browser executions without changing file-and-title identity."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))  # after shared/scripts: tests/ has its own `tools`

import pytest  # noqa: E402

from _cascade_trigger_fixtures import hermetic_git, make_repo  # noqa: E402, F401 - autouse fixture
from _surface_check_fixtures import check, cli_block, playwright, stage, write_entry  # noqa: E402

INBOX = "e2e/inbox.spec.ts"
OTHER = "e2e/other.spec.ts"
RUNNER = f"npx playwright test {INBOX}"


def _case(project: str, *attempts: str) -> dict:
    return {"projectName": project, "results": [{"status": status} for status in attempts]}


def _report(root: Path, cases: list[dict]) -> dict:
    return {
        "config": {"rootDir": str(root / "e2e")},
        "suites": [
            {"file": "inbox.spec.ts", "suites": [
                {"title": "Inbox", "specs": [{"title": "opens the inbox", "tests": cases}]},
            ]},
            *playwright(["unrelated pass"], "other.spec.ts")["suites"],
        ],
    }


@pytest.mark.covers("FR-01.11/AC07")
@pytest.mark.parametrize("runner", [RUNNER, "npx playwright test"])
@pytest.mark.parametrize("separate_suites", [False, True])
def test_distinct_viewports_count_behind_one_traceability_id(tmp_path, runner, separate_suites):
    root, sha = make_repo(tmp_path, {INBOX: "// inbox\n"})
    widths = (390, 820, 1180)
    report = _report(root, [_case(str(width), "passed") for width in widths])
    report["suites"].pop()  # only the Inbox in these runs
    if separate_suites:
        report["suites"][0]["suites"] = [
            {"title": f"Inbox {width}px", "specs": [
                {"title": "opens the inbox", "tests": [_case("chromium", "passed")]},
            ]}
            for width in widths
        ]
    stage(root, pw=report)
    write_entry(root, {**cli_block(tests_run=3, runner=runner), "surface": "web"})
    result = check(root, sha)
    assert result.ok, result.detail
    assert "3 passing case(s) in 1 test(s)" in result.detail


@pytest.mark.covers("FR-01.11/AC07")
def test_skips_unrelated_passes_and_retry_attempts_do_not_inflate_the_named_count(tmp_path):
    root, sha = make_repo(tmp_path, {INBOX: "// inbox\n", OTHER: "// other\n"})
    stage(root, pw=_report(root, [_case("390", "failed", "passed"), _case("820", "skipped"), _case("1180")]))
    write_entry(root, {**cli_block(tests_run=1, runner=RUNNER), "surface": "web"})
    assert check(root, sha).ok
    write_entry(root, {**cli_block(tests_run=2, runner=RUNNER), "surface": "web"})
    result = check(root, sha)
    assert result.is_failure and "only 1 passing web" in result.detail


@pytest.mark.covers("FR-01.11/AC07")
@pytest.mark.parametrize("failure", ["failed", "timedOut", "interrupted"])
def test_a_passing_viewport_cannot_hide_another_viewports_failure(tmp_path, failure):
    root, sha = make_repo(tmp_path, {INBOX: "// inbox\n", OTHER: "// other\n"})
    report = _report(root, [_case("390", "passed"), _case("820", failure)])
    report["suites"][0]["suites"][0]["specs"].append({"title": "another pass", "tests": [_case("390", "passed")]})
    stage(root, pw=report)
    write_entry(root, {**cli_block(tests_run=1, runner=RUNNER), "surface": "web"})
    result = check(root, sha)
    assert result.is_failure and "failing" in result.detail and "opens the inbox" in result.detail
