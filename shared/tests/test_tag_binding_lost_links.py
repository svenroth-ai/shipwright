"""F11 tag gate, lost links (campaign test-binding-classes, unit S1a).

Red-before: criteria about behaviour that existed but was silent (a swap, a dropped second tag, a deleted
test) fail on ``main`` because the lost link is not reported at all; criteria about the new machinery
(``tag-misfit``, the verdict, the operator record) fail on ``main`` because the code does not know them.
Manifests are hand-built dicts in the collector's shape; the run is :func:`evaluate`.
"""

from __future__ import annotations


import pytest

from lib.misfit_records import parse_records
from lib.reason_codes import REASON_CODES
from tools.verifiers._tag_binding_core import evaluate

F = "tests/test_mod.py"
T1, T2, T3 = f"{F}::test_one", f"{F}::test_two", f"{F}::test_three"
BODY = "def test_{n}():\n    assert {n!r}\n"
SHA = "a" * 40


def _src(*names):
    return "\n\n".join(BODY.format(n=n) for n in names)


def _links(*pairs):
    """``(test, 'FR-x'|'FR-x/ACnn')`` pairs -> a manifest of two requirements."""
    reqs: dict = {}
    for test, unit in pairs:
        fr, _, ac = unit.partition("/")
        node = reqs.setdefault(f"01::{fr}", {"tests": {"unit": []}, "acs": {}})
        link = {"id": test, "path": test}
        if ac:
            node["acs"].setdefault(ac, {"tests": {"unit": []}})["tests"]["unit"].append(link)
        else:
            node["tests"]["unit"].append(link)
    return {"requirements": reqs, "untagged_tests": [], "orphans": [], "invalid_tags": [],
            "bare_fr_bindings": [(test, unit) for test, unit in pairs if "/" not in unit]}


def _run(base_pairs, head_pairs, base_src=None, head_src=None, exemptions=(), records=None, share=1.0):
    base_src = base_src if base_src is not None else _src("one", "two", "three")
    head_src = head_src if head_src is not None else base_src
    files = {"base": {F: base_src}, "head": {F: head_src}}
    return evaluate(_links(*base_pairs), _links(*head_pairs), {F}, lambda p, s: files[s].get(p, ""),
                    list(exemptions), set(), frozenset(), records, share)


def _misfit(test, fr):
    return {"kind": "test_exemption", "scope": f"{test}::{fr}", "reason_code": "tag-misfit"}


def _records(verdicts=(), operator=(), current=lambda sha: None):
    record = {"reviews": {"code": {"status": "completed", "verdict": "pass", "recorded_by": "code-reviewer",
                                   "reviewed_commit": SHA,
                                   "misfit_verdicts": [{"kind": "verdict", "scope": s, "reason_code": c}
                                                       for s, c in verdicts]}},
              "operator_records": {"reviewed_commit": SHA, "items": [
                  {"kind": "operator_decision", "scope": s, "reason_code": c} for c, s in operator]}}
    return parse_records(record, current)


def _kinds(v):
    return sorted((k, t) for k, t, _w in v.findings)


BASE_TWO_TAGS = [(T1, "FR-01.01"), (T1, "FR-01.02"), (T2, "FR-01.01"), (T3, "FR-01.02")]
DROP_ONE = [(T1, "FR-01.01"), (T2, "FR-01.01"), (T3, "FR-01.02")]  # T1 loses FR-01.02, T3 keeps it covered


@pytest.mark.covers("FR-01.11/AC148")
def test_dropping_one_of_two_tags_without_record_is_a_lost_link():
    v = _run(BASE_TWO_TAGS, DROP_ONE)
    assert _kinds(v) == [("lost-link", f"{T1}::FR-01.02")]
    assert v.lost == [f"{T1}::FR-01.02"]


@pytest.mark.covers("FR-01.11/AC148")
def test_tag_misfit_with_exemption_and_accept_verdict_passes():
    line = f"{T1}::FR-01.02"
    v = _run(BASE_TWO_TAGS, DROP_ONE, exemptions=[_misfit(T1, "FR-01.02")], records=_records([(line, "accept")]))
    assert v.findings == []
    assert v.lost == [line]  # still reported, now accepted


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("verdicts", [
    [],                                                                                     # no verdict entry
    [(f"{T1}::FR-01.02", "refuse")],                                                        # refused
    [(f"{T1}::FR-01.02", "accept"), (f"{T1}::FR-01.02", "refuse")],                         # conflicting: neither honoured
    [(f"{T2}::FR-01.01", "accept")],                                                        # a verdict for another line
])
def test_tag_misfit_without_an_accepting_verdict_fails(verdicts):
    v = _run(BASE_TWO_TAGS, DROP_ONE, exemptions=[_misfit(T1, "FR-01.02")], records=_records(verdicts))
    assert ("lost-link", f"{T1}::FR-01.02") in _kinds(v)


@pytest.mark.covers("FR-01.11/AC148")
def test_verdict_without_the_authors_tag_misfit_exemption_does_not_accept():
    line = f"{T1}::FR-01.02"
    v = _run(BASE_TWO_TAGS, DROP_ONE, records=_records([(line, "accept")]))
    assert ("lost-link", line) in _kinds(v)


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("row_change", [
    {"reviewed_commit": "b" * 40},      # another commit: current() says so below
    {"recorded_by": "operator"},        # author-supplied
    {"status": "not_run"},              # not a completed pass
    {"verdict": None},                  # no pass verdict
    {"reviewed_commit": None},          # unbound
])
def test_verdict_bound_to_commit_and_source(row_change):
    line = f"{T1}::FR-01.02"
    row = {"status": "completed", "verdict": "pass", "recorded_by": "code-reviewer", "reviewed_commit": SHA,
           "misfit_verdicts": [{"kind": "verdict", "scope": line, "reason_code": "accept"}], **row_change}
    recs = parse_records({"reviews": {"code": row}}, lambda sha: "stale" if sha == "b" * 40 else None)
    assert recs.verdicts == {} and recs.problems
    v = _run(BASE_TWO_TAGS, DROP_ONE, exemptions=[_misfit(T1, "FR-01.02")], records=recs)
    kinds = [k for k, _t, _w in v.findings]
    assert "lost-link" in kinds and "bad-misfit-record" in kinds  # a record that is not honoured always fails the gate


@pytest.mark.covers("FR-01.11/AC148")
def test_swap_reports_exactly_one_lost_link_and_needs_misfit_or_move():
    base = [(T1, "FR-01.01"), (T2, "FR-01.01"), (T3, "FR-01.02")]
    head = [(T1, "FR-01.02"), (T2, "FR-01.01"), (T3, "FR-01.02")]  # T1: FR-01.01 -> FR-01.02
    v = _run(base, head)
    assert v.lost == [f"{T1}::FR-01.01"]
    assert _kinds(v) == [("lost-link", f"{T1}::FR-01.01")]


@pytest.mark.covers("FR-01.11/AC148")
def test_a_test_dropped_from_its_only_tag_lifts_tag_removed_once_accepted():
    base = [(T1, "FR-01.01"), (T2, "FR-01.01")]
    head_manifest = _links((T2, "FR-01.01"))
    head_manifest["untagged_tests"] = [T1]
    line = f"{T1}::FR-01.01"
    files = {F: _src("one", "two")}
    args = (_links(*base), head_manifest, {F}, lambda p, s: files.get(p, ""))
    plain = evaluate(*args, [], set(), frozenset())
    assert {k for k, _t, _w in plain.findings} == {"tag-removed"}  # the lost link rides on it
    ok = evaluate(*args, [_misfit(T1, "FR-01.01")], set(), frozenset(), _records([(line, "accept")]))
    assert ok.findings == []


@pytest.mark.covers("FR-01.11/AC148")
def test_a_pure_move_is_not_a_lost_link_but_a_changed_body_is():
    base = [(T1, "FR-01.01"), (T2, "FR-01.02")]
    moved_src = _src("one", "two").replace("def test_one", "def test_uno")
    new = f"{F}::test_uno"
    v = _run(base, [(new, "FR-01.01"), (T2, "FR-01.02")], head_src=moved_src)
    assert v.lost == [] and v.findings == []
    changed_body = moved_src.replace("assert 'one'", "assert 'something else'")
    v = _run(base, [(new, "FR-01.01"), (T2, "FR-01.02")], head_src=changed_body)
    assert v.lost == [f"{T1}::FR-01.01"]


@pytest.mark.covers("FR-01.11/AC148")
def test_a_move_is_one_to_one_two_identical_deleted_tests_cannot_share_one_replacement():
    src = "def test_one():\n    assert 1\n\n\ndef test_two():\n    assert 1\n"
    head_src = "def test_uno():\n    assert 1\n"
    new = f"{F}::test_uno"
    v = _run([(T1, "FR-01.01"), (T2, "FR-01.01")], [(new, "FR-01.01")], src, head_src)
    assert len(v.lost) == 1 and v.lost[0].startswith(F)  # one of the two is paired, the other stays lost


@pytest.mark.covers("FR-01.11/AC148")
def test_a_move_must_keep_the_criteria_covered():
    base = [(T1, "FR-01.01/AC01"), (T2, "FR-01.01")]
    moved_src = _src("one", "two").replace("def test_one", "def test_uno")
    new = f"{F}::test_uno"
    v = _run(base, [(new, "FR-01.01"), (T2, "FR-01.01")], head_src=moved_src)  # requirement kept, AC01 not
    assert v.lost == [f"{T1}::FR-01.01"]


@pytest.mark.covers("FR-01.11/AC148")
def test_a_deleted_test_counts_its_links_as_lost():
    v = _run([(T1, "FR-01.01"), (T2, "FR-01.01")], [(T2, "FR-01.01")], head_src=_src("two", "three"))
    assert v.lost == [f"{T1}::FR-01.01"]


@pytest.mark.covers("FR-01.11/AC148")
def test_last_test_of_a_requirement_needs_the_deliberately_uncovered_record():
    base, head = [(T1, "FR-01.01"), (T2, "FR-01.02")], [(T2, "FR-01.02"), (T3, "FR-01.02")]
    # FR-01.01 stays a live requirement at head (it keeps a node), but no test is linked to it any more
    head_m = _links(*head)
    head_m["requirements"]["01::FR-01.01"] = {"tests": {}, "acs": {}}
    line = f"{T1}::FR-01.01"
    files = {F: _src("one", "two", "three")}

    def run(exemptions, records):
        return evaluate(_links(*base), head_m, {F}, lambda p, s: files.get(p, ""), exemptions, set(), frozenset(),
                        records, 1.0)

    accepted = _records([(line, "accept")])
    bad = run([_misfit(T1, "FR-01.01")], accepted)
    assert _kinds(bad) == [("lost-link-uncovered", "FR-01.01")]  # tag-misfit alone never excuses an uncovered unit
    ok = run([_misfit(T1, "FR-01.01")], _records([(line, "accept")], [("deliberately-uncovered", "FR-01.01")]))
    assert ok.findings == []


@pytest.mark.covers("FR-01.11/AC148")
def test_share_threshold_boundary_and_operator_record():
    base = [(T1, "FR-01.01"), (T2, "FR-01.01"), (T3, "FR-01.02"), (f"{F}::test_four", "FR-01.02")]
    head = [(T2, "FR-01.01"), (T3, "FR-01.02"), (f"{F}::test_four", "FR-01.02")]  # one of four lost = 25%
    src = _src("one", "two", "three", "four")
    acc = _records([(f"{T1}::FR-01.01", "accept")])
    ex = [_misfit(T1, "FR-01.01")]
    assert _run(base, head, src, src, ex, acc, share=0.25).findings == []                 # equal passes
    over = _run(base, head, src, src, ex, acc, share=0.24)
    assert _kinds(over) == [("lost-link-share", "change")]                                     # above needs the record
    rec = _records([(f"{T1}::FR-01.01", "accept")], [("lost-link-share", "change")])
    assert _run(base, head, src, src, ex, rec, share=0.24).findings == []


@pytest.mark.covers("FR-01.11/AC148")
def test_share_with_no_eligible_link_is_zero():
    v = _run([], [], share=0.0)
    assert v.findings == [] and v.lost == []


@pytest.mark.covers("FR-01.11/AC148")
def test_unchanged_files_and_retired_requirements_are_not_counted():
    # the file is not in the diff: the same manifests regenerated differently must not mass-fail
    v = evaluate(_links((T1, "FR-01.01")), _links(), set(), lambda p, s: "", [], set(), frozenset(), None, 0.0)
    assert v.findings == []
    # FR-01.01 no longer exists at head: the removal gate owns that
    v = _run([(T1, "FR-01.01"), (T2, "FR-01.02")], [(T2, "FR-01.02")])
    assert v.lost == []


@pytest.mark.covers("FR-01.11/AC148")
def test_unused_tag_misfit_only_warns():
    v = _run(BASE_TWO_TAGS, BASE_TWO_TAGS, exemptions=[_misfit(T1, "FR-01.01")])
    assert v.findings == [] and any("matches no lost link" in w for w in v.warnings)


@pytest.mark.covers("FR-01.11/AC148")
def test_a_misfit_exemption_never_excuses_an_untagged_added_test():
    # the scope names `file::test::FR`, so it cannot be mistaken for the per-test exemption of an added test
    files = {F: _src("one", "four")}
    head_m = _links((T1, "FR-01.01"))
    head_m["untagged_tests"] = [f"{F}::test_four"]
    v = evaluate(_links((T1, "FR-01.01")), head_m, {F}, lambda p, s: files.get(p, ""),
                 [_misfit(f"{F}::test_four", "FR-01.01")], set(), frozenset(), None, 1.0)
    assert ("untagged-added", f"{F}::test_four") in _kinds(v)


@pytest.mark.covers("FR-01.11/AC148")
def test_vocabulary_has_the_closed_codes():
    assert "tag-misfit" in REASON_CODES["test_exemption"]
    assert REASON_CODES["verdict"] == {"accept", "refuse"}
    assert {"deliberately-uncovered", "lost-link-share"} == REASON_CODES["operator_decision"]


@pytest.mark.covers("FR-01.11/AC148")
def test_operator_records_are_bound_to_a_current_commit():
    block = {"reviewed_commit": SHA, "items": [{"kind": "operator_decision", "scope": "change",
                                               "reason_code": "lost-link-share"}]}
    assert parse_records({"operator_records": block}, lambda s: None).operator == {("lost-link-share", "change")}
    stale = parse_records({"operator_records": block}, lambda s: "code changed after the review")
    assert stale.operator == frozenset() and stale.problems
    wrong_kind = {"reviewed_commit": SHA, "items": [{"kind": "verdict", "scope": "change", "reason_code": "accept"}]}
    assert parse_records({"operator_records": wrong_kind}, lambda s: None).problems
