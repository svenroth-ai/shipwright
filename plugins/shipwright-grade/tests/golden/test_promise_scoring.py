"""Promise tests of FR-01.18/AC04 to AC07 and AC09: what is not measured, the cap, and product intent."""

from __future__ import annotations

import pytest

from .promise_support import Bench, records_commits

_NOT_APPLICABLE = "not applicable - this repository declares no product intent"
_WOULD_LIGHT = "Controls Shipwright would light up"


def _weighted(report):
    measured = [d for d in report["dimensions"] if d["score"] is not None]
    return 100 * sum(d["weight"] * d["score"] for d in measured) / sum(d["weight"] for d in measured)


def _unmeasured(report):
    return [d for d in report["dimensions"] if d["score"] is None]


@pytest.mark.covers("FR-01.18/AC04")
def test_ac04_a_dimension_that_cannot_be_determined_is_marked_and_left_out_of_the_score(tmp_path):
    bench = Bench(tmp_path / "world")
    reports = [bench.report("sample"), bench.report("managed"), bench.report("no-tests"),
               bench.report("sample", "--allow-network", gh="absent")]
    for report in reports:
        unmeasured = _unmeasured(report)
        assert unmeasured, report["target_display"]  # otherwise this proves nothing
        assert all(d["status"] == "n/a" for d in unmeasured)
        assert all(d["status"] != "n/a" for d in report["dimensions"] if d["score"] is not None)
        assert (report["na_count"], report["measurable_count"]) == (
            len(unmeasured), len(report["dimensions"]) - len(unmeasured))
        assert "Capped:" not in report["verdict"], report["target_display"]
        assert abs(report["score"] - _weighted(report)) < 0.06, report["target_display"]
        # counting the unmeasured as zero would give another number
        assert abs(report["score"] - 100 * sum(d["weight"] * (d["score"] or 0) for d in report["dimensions"])) > 1
    terminal = bench.text("sample")
    for line in terminal.splitlines():
        if line.lstrip().startswith("[N/A]"):
            assert " N/A " in line.replace("[N/A]", "") and " 0.00" not in line, line
    assert terminal.count("[N/A]") == len(_unmeasured(reports[0]))


@pytest.mark.covers("FR-01.18/AC05")
def test_ac05_when_nothing_can_be_measured_the_answer_is_not_gradeable_and_never_the_worst_grade(tmp_path):
    bench = Bench(tmp_path / "world")
    report = bench.report("empty")
    assert report["measurable_count"] == 0 and report["na_count"] == len(report["dimensions"])
    assert (report["gradeable"], report["grade"], report["score"]) == (False, "?", None)
    assert "Not gradeable" in report["verdict"]
    for form in ("terminal", "markdown", "html"):
        page = bench.text("empty", form)
        assert "Not gradeable" in page and "Control Grade: F" not in page, form
    # the web page shows the letter in its own element, without the words "Control Grade:"
    assert 'class="grade grade-na">?</div>' in page and 'class="grade grade-f' not in page


@pytest.mark.covers("FR-01.18/AC06")
def test_ac06_a_missing_control_caps_the_headline_grade_and_says_why(tmp_path):
    """Every measured dimension is full here, so without the cap the grade would be an A."""
    bench = Bench(tmp_path / "world")
    report = bench.report("well-run")
    assert abs(_weighted(report) - 100) < 1e-9
    assert report["grade"] != "A" and report["score"] < 90
    why = "change reconciliation not measured"
    assert "Capped:" in report["verdict"] and why in report["verdict"]
    assert any(why in reason for reason in report["reasons"])
    for form in ("terminal", "markdown", "html"):
        assert why in bench.text("well-run", form), form


@pytest.mark.covers("FR-01.18/AC06")
def test_ac06_a_broken_control_caps_the_headline_grade_and_says_why(tmp_path):
    """The project's own records say the suite failed; the average of the rest would still pass."""
    bench = Bench(tmp_path / "world")
    subject, files = records_commits()[0]
    events = files["shipwright_events.jsonl"].replace('"passed": 3', '"passed": 1')
    assert events != files["shipwright_events.jsonl"]
    bench.add_repo("failing", [(subject, {**files, "shipwright_events.jsonl": events})])
    report = bench.report("failing")
    assert _weighted(report) >= 70
    assert report["grade"] == "F" and report["score"] < 50
    assert any("test health failing" in reason for reason in report["reasons"])
    assert "test health failing" in bench.text("failing")


@pytest.mark.covers("FR-01.18/AC07")
@pytest.mark.parametrize("target", ["sample", "managed", "empty"])
def test_ac07_what_could_not_be_determined_is_named_as_controls_adopting_would_light_up(target, tmp_path):
    bench = Bench(tmp_path / "world")
    report = bench.report(target)
    labels = [d["label"] for d in _unmeasured(report)]
    assert labels and report["controls_shipwright_would_light"] == labels
    listed = [line for line in bench.text(target).splitlines() if line.startswith(_WOULD_LIGHT)]
    assert listed == [f"{_WOULD_LIGHT}: {', '.join(labels)}"]
    markdown = bench.text(target, "markdown")
    section = markdown.split(f"## {_WOULD_LIGHT}", 1)[1].split("\n## ", 1)[0].split("\n**", 1)[0]
    assert [line[2:] for line in section.splitlines() if line.startswith("- ")] == labels
    page = bench.text(target, "html")
    listing = page.split('class="light-list"', 1)[1].split("</ul>", 1)[0]
    assert listing.count("<li>") == len(labels) and all(f"<li>{label}</li>" in listing for label in labels)


@pytest.mark.covers("FR-01.18/AC09")
@pytest.mark.parametrize("target", ["sample", "managed", "empty"])
def test_ac09_without_a_product_intent_every_text_form_says_so_and_the_grade_is_unaffected(target, tmp_path):
    """The JSON form carries no intent line, on purpose: the criterion speaks of the text forms."""
    bench = Bench(tmp_path / "world")
    declared = bench.with_intent(target, "declared")
    for form in ("terminal", "markdown", "html"):
        assert _NOT_APPLICABLE in bench.text(target, form), form
        assert _NOT_APPLICABLE not in bench.text(declared, form), form
    plain, other = bench.report(target), bench.report(declared)
    assert (plain["grade"], plain["score"], plain["reasons"]) == (other["grade"], other["score"], other["reasons"])
    scored = [(d["key"], d["weight"], d["score"], d["status"]) for d in plain["dimensions"]]
    assert scored == [(d["key"], d["weight"], d["score"], d["status"]) for d in other["dimensions"]]
    assert not [d for d in plain["dimensions"] if "intent" in (d["key"] + d["label"] + d["detail"]).lower()]
