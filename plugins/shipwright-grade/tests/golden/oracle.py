"""What a scenario must show per acceptance criterion of FR-01.18, judged from the runs themselves.

A judge reads only what a run printed, its exit code and the calls it made, never the committed
trace, so a re-recorded trace cannot make a broken promise pass.
"""

from __future__ import annotations

from typing import Any

import golden_trace as gt

from .launcher import UNANSWERED, UNSEAMED

Results = dict[str, gt.StepResult]

_INTENT_NONE = "not applicable - this repository declares no product intent"
_INTENT_SOME = "not scored - this repository has a .shipwright/planning/intent.md"
_PROBE = "--json visibility"


def _reports(results: Results) -> list[dict[str, Any]]:
    return [r.output["report"] for r in results.values() if "report" in r.output]


def _calls(result: gt.StepResult) -> list[str]:
    return [" ".join(c["argv"]) for c in result.output["calls"]]


def _gh_calls(result: gt.StepResult) -> list[str]:
    return [c for c in _calls(result) if c.startswith("gh ")]


def _weighted(report: dict) -> float:
    measured = [d for d in report["dimensions"] if d["score"] is not None]
    return 100 * sum(d["weight"] * d["score"] for d in measured) / sum(d["weight"] for d in measured)


def ac01_report_and_target_untouched(sid: str, results: Results) -> None:
    for label, result in results.items():
        out = result.output
        assert out["targets_unchanged"], f"{sid}/{label}: a graded repository changed"
        assert out["scratch_purged"], f"{sid}/{label}: a temporary clone was left behind"
        if result.exit_code != 0:
            assert out["stderr"].startswith("shipwright-grade: "), f"{sid}/{label}: {out['stderr']}"
        elif "report" in out:
            assert out["report"]["grade"], f"{sid}/{label}: no grade"
            for dim in out["report"]["dimensions"]:
                assert {"score", "detail", "provenance"} <= set(dim), f"{sid}/{label}: {dim['key']}"
                assert dim["detail"] and dim["provenance"]["mode"], f"{sid}/{label}: {dim['key']}"
        else:
            assert "Control Grade" in out["stdout"], f"{sid}/{label}: no report"


def ac02_same_state_same_grade(sid: str, results: Results) -> None:
    for other in ("json-again", "dot"):
        assert results["json"].output["report"] == results[other].output["report"], other


def ac03_one_rubric(sid: str, results: Results) -> None:
    managed = results["managed"].output["report"]
    outside = results["json"].output["report"]
    assert (managed["mode"], outside["mode"]) == ("authoritative", "heuristic")
    assert results["stale"].output["report"]["mode"] == "heuristic"
    rubric = [(d["key"], d["weight"]) for d in outside["dimensions"]]
    assert [(d["key"], d["weight"]) for d in managed["dimensions"]] == rubric
    assert managed["schema_version"] == outside["schema_version"]


def ac04_unmeasured_is_marked_and_excluded(sid: str, results: Results) -> None:
    for report in _reports(results):
        unmeasured = [d for d in report["dimensions"] if d["score"] is None]
        assert all(d["status"] == "n/a" for d in unmeasured)
        assert report["na_count"] == len(unmeasured)
        if report["gradeable"] and "Capped:" not in report["verdict"]:
            assert abs(report["score"] - _weighted(report)) < 0.06, report["target_display"]


def ac05_nothing_measurable_is_not_f(sid: str, results: Results) -> None:
    report = results["empty"].output["report"]
    assert (report["gradeable"], report["grade"], report["score"]) == (False, "?", None)
    assert report["measurable_count"] == 0


def ac06_missing_control_caps_the_headline(sid: str, results: Results) -> None:
    report = results["capped"].output["report"]
    assert _weighted(report) == 100
    assert (report["grade"], report["score"]) == ("B", 89.0)
    assert "Capped:" in report["verdict"] and "reconciliation" in report["reasons"][0]


def ac07_unmeasured_are_named_as_controls(sid: str, results: Results) -> None:
    for report in _reports(results):
        if report["gradeable"]:
            unmeasured = [d["label"] for d in report["dimensions"] if d["score"] is None]
            assert report["controls_shipwright_would_light"] == unmeasured


def ac08_private_needs_two_consents(sid: str, results: Results) -> None:
    # The visibility question itself is the one call a single consent allows.
    for label in ("one-consent", "url-private"):
        gh = _gh_calls(results[label])
        assert len(gh) == 1 and gh[0].endswith(_PROBE), f"{label}: {gh}"
        assert not results[label].output["report"]["network_enabled"]
    for label in ("private-flag-alone", "no-flag"):
        assert _calls(results[label]) == [], label
    assert results["two-consents"].output["report"]["network_enabled"]
    # Today, recorded and not endorsed (finding F-03): for a web address the private flag alone
    # enriches, because a github.com address already counts as the first consent.
    assert results["url-private-flag-alone"].output["report"]["network_enabled"]


def ac09_intent_is_said_and_never_scored(sid: str, results: Results) -> None:
    for label in ("terminal", "markdown", "html"):
        assert _INTENT_NONE in results[label].output["stdout"], label
    assert _INTENT_SOME in results["intent-terminal"].output["stdout"]
    plain, declared = (results[k].output["report"] for k in ("json", "intent-json"))
    assert (plain["grade"], plain["score"]) == (declared["grade"], declared["score"])


JUDGES = {f"FR-01.18/AC{n:02d}": judge for n, judge in enumerate((
    ac01_report_and_target_untouched, ac02_same_state_same_grade, ac03_one_rubric,
    ac04_unmeasured_is_marked_and_excluded, ac05_nothing_measurable_is_not_f,
    ac06_missing_control_caps_the_headline, ac07_unmeasured_are_named_as_controls,
    ac08_private_needs_two_consents, ac09_intent_is_said_and_never_scored), start=1)}


def _consent_by_scenario(sid: str, results: Results) -> None:
    """The truth-table cell of each scenario: who may call GitHub at all."""
    if sid == "S1":
        assert not any(_calls(r) for r in results.values()), "S1: something left the machine"
    elif sid == "S2":
        assert results["network"].output["report"]["network_enabled"]
        assert _gh_calls(results["gh-absent"]) and not results["gh-absent"].output["report"]["network_enabled"]
    elif sid == "S3":
        assert results["url"].output["report"]["network_enabled"]
        # Finding F-15: a name/name that is no folder is stopped, and no clone or gh call is made.
        assert results["shorthand"].exit_code == 2 and _calls(results["shorthand"]) == []
        said = results["shorthand"].output["stderr"]
        assert "does not exist where the command runs" in said and "web address must be written in full" in said
        assert results["unreachable"].exit_code == 2 and not _gh_calls(results["unreachable"])
    elif sid == "S4":
        for label in ("other-host", "other-host-asked", "company-github", "company-github-asked", "no-clone", "http-scheme"):
            assert _gh_calls(results[label]) == [], label
        assert _calls(results["no-clone"]) == _calls(results["http-scheme"]) == []
        # A company server's repository is not a github.com one, even when enrichment is asked for.
        assert not results["company-github-asked"].output["report"]["network_enabled"]


def _masked_in_the_trace(sid: str, results: Results) -> None:
    """The recorder masks commit ids and dates, so a wrong one is only visible here."""
    for label, result in results.items():
        report = result.output.get("report")
        if not report or not report["gradeable"]:
            continue
        if report["mode"] == "authoritative":
            assert "2024-01-02 \u2192 2024-01-02" in report["verified_from"], f"{sid}/{label}"
            assert any("(2024-01-02)" in d["detail"] for d in report["dimensions"]), f"{sid}/{label}"
            continue
        head = result.output["head"]
        stamped = report["verified_from"].split("@ ")[1].split()[0]
        fresh = [d["provenance"].get("freshness") for d in report["dimensions"]]
        for sha in [stamped, *(f for f in fresh if f and f != "n/a")]:  # "n/a" stays visible in the trace
            assert len(sha) >= 7 and head.startswith(sha), f"{sid}/{label}: {sha} is not HEAD {head}"


def judge(sid: str, acs: tuple[str, ...], results: Results) -> None:
    stray = [c["argv"] for r in results.values() for c in r.output["calls"] if c["exit"] in (UNANSWERED, UNSEAMED)]
    assert not stray, f"{sid}: calls past the stand-ins: {stray}"
    for ac in acs:
        JUDGES[ac](sid, results)
    _masked_in_the_trace(sid, results)
    _consent_by_scenario(sid, results)
