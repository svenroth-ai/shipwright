"""Promise tests of FR-01.18/AC01 to AC03: the report, the untouched repository, the same grade, one rubric.

What the findings leave unproven is said on the test it concerns. A fix of a finding must stay
possible: nothing here asserts behaviour that a finding calls wrong.
"""

from __future__ import annotations

import html
import os

import pytest

from .promise_support import PUBLIC_URL, Bench, records_commits


def _weighted(report):
    measured = [d for d in report["dimensions"] if d["score"] is not None]
    return 100 * sum(d["weight"] * d["score"] for d in measured) / sum(d["weight"] for d in measured)


def _letter(score):
    return next(letter for floor, letter in ((90, "A"), (80, "B"), (70, "C"), (50, "D"), (0, "F")) if score >= floor)


def _snapshot(root):
    """Every entry below ``root``, ``.git`` included: bytes, modification time and mode of each file."""
    entries = {}
    for path in sorted(root.rglob("*")):
        stat = path.stat()
        entries[path.relative_to(root).as_posix()] = (
            (path.read_bytes(), stat.st_mtime_ns, stat.st_mode) if path.is_file() else ("dir", stat.st_mode))
    return entries


@pytest.mark.covers("FR-01.18/AC01")
@pytest.mark.parametrize("target,source", [("sample", "heuristic"), ("managed", "authoritative")])
def test_ac01_the_report_gives_a_grade_with_score_evidence_and_source_per_dimension(target, source, tmp_path):
    """The terminal and markdown forms name the source once for the whole report, not per dimension."""
    bench = Bench(tmp_path / "world")
    report = bench.report(target)
    assert report["grade"] == _letter(report["score"]) and report["mode"] == source
    assert len(report["dimensions"]) == 7
    for dim in report["dimensions"]:
        assert dim["detail"] and dim["provenance"]["source"], dim["key"]
        assert dim["provenance"]["mode"] == ("unavailable" if dim["score"] is None else source), dim["key"]
    assert any(d["score"] is not None for d in report["dimensions"])
    page = bench.text(target, "html")
    for dim in report["dimensions"]:
        assert html.escape(dim["provenance"]["source"], quote=False) in page, dim["key"]
        if dim["score"] is not None:  # an unmeasured card shows plain words instead of the detail
            assert html.escape(dim["detail"], quote=False) in page, dim["key"]
    terminal, markdown = bench.text(target), bench.text(target, "markdown")
    assert f"Control Grade: {report['grade']}" in terminal and source in terminal
    assert f"# Control Grade: {report['grade']}" in markdown and source in markdown
    for dim in report["dimensions"]:
        score = "N/A" if dim["score"] is None else f"{dim['score']:.2f}"
        # the row of this dimension; both forms may cut a long detail short
        for form, opening, cut in ((terminal, "  [", 80), (markdown, "| ", 100)):
            rows = [line for line in form.splitlines() if line.startswith(opening) and dim["label"][:30] in line]
            assert len(rows) == 1, (dim["key"], rows)
            assert score in rows[0] and dim["detail"][:cut] in rows[0], rows[0]


@pytest.mark.covers("FR-01.18/AC01")
def test_ac01_grading_leaves_every_file_of_the_repository_as_it_was(tmp_path):
    """Both grading paths, every output form, with and without the network, a refusal and a web address.

    The work trees are dirty beforehand: a run that stashed, staged or cleaned anything would show.
    """
    bench = Bench(tmp_path / "world")
    for name in ("sample", "managed"):
        (bench.path(name) / "app" / "api.py").write_bytes(b"# edited, not committed\n")
        (bench.path(name) / "untracked.txt").write_bytes(b"mine\n")
    graded = (bench.world.root / "targets", bench.world.origin)
    before = [_snapshot(root) for root in graded]
    assert before[0] and before[1]
    for target in ("sample", "managed"):
        for form in ("terminal", "json", "markdown", "html"):
            assert bench.grade(target, "--format", form).exit_code == 0, (target, form)
    assert bench.grade(".", "--format", "json").exit_code == 0
    assert bench.report("sample", "--allow-network", junit=True)["network_enabled"]
    assert bench.report("sample", "--allow-network", "--allow-network-private", gh="private")["network_enabled"]
    assert bench.grade("empty").exit_code == 0
    assert bench.grade("plain-dir").exit_code == 2
    cloned = bench.grade(PUBLIC_URL, "--format", "json", clones=(PUBLIC_URL,))
    assert cloned.exit_code == 0 and cloned.output["report"]["grade"]
    assert cloned.output["scratch_purged"]
    assert [_snapshot(root) for root in graded] == before


@pytest.mark.covers("FR-01.18/AC02")
@pytest.mark.parametrize("target", ["sample", "managed", "well-run"])
def test_ac02_the_same_commit_graded_again_and_from_a_second_clone_gets_the_same_grade(target, tmp_path):
    """Unproven here, by finding: a web address enriched from the code host (F-06), a checkout with
    installed packages, uncommitted files or more history than the clone fetches (F-07), and a
    project holding both an old and a new event log (F-08)."""
    bench = Bench(tmp_path / "world")
    first, again = bench.report(target), bench.report(target)
    clone = bench.fresh_clone(target, "elsewhere")
    for path in bench.path(clone).rglob("*"):
        if path.is_file() and ".git" not in path.parts:
            os.utime(path, (1_000_000_000, 1_000_000_000))
    assert first == again == bench.report(clone)
    assert bench.text(target) == bench.text(clone)


@pytest.mark.covers("FR-01.18/AC03")
def test_ac03_a_managed_repository_and_an_outside_one_are_measured_on_one_rubric_by_one_engine(tmp_path):
    """The dashboard itself is not run here: what is shown is that both paths of the grade share the
    dimensions, the weights, the average, the letter bands and the cap on a failing control."""
    bench = Bench(tmp_path / "world")
    failing = records_commits()
    subject, files = failing[0]
    events = files["shipwright_events.jsonl"].replace('"passed": 3', '"passed": 1')
    assert events != files["shipwright_events.jsonl"]
    bench.add_repo("failing", [(subject, {**files, "shipwright_events.jsonl": events})])
    reports = {name: bench.report(name) for name in ("sample", "no-tests", "well-run", "managed", "failing")}
    assert {r["mode"] for r in reports.values()} == {"heuristic", "authoritative"}
    rubric = [(d["key"], d["label"], d["weight"]) for d in reports["sample"]["dimensions"]]
    assert abs(sum(weight for _, _, weight in rubric) - 1) < 1e-9
    for name, report in reports.items():
        assert [(d["key"], d["label"], d["weight"]) for d in report["dimensions"]] == rubric, name
        assert report["schema_version"] == reports["sample"]["schema_version"], name
        assert report["grade"] == _letter(report["score"]), name
        assert report["score"] <= _weighted(report) + 0.06, name
        if "Capped:" not in report["verdict"] and "failing" not in " ".join(report["reasons"]):
            assert abs(report["score"] - _weighted(report)) < 0.06, name
    assert reports["failing"]["mode"] == "authoritative" and reports["failing"]["grade"] == "F"
    assert reports["well-run"]["mode"] == "heuristic" and "Capped:" in reports["well-run"]["verdict"]
