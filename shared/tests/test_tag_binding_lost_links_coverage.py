"""Lost links: criterion coverage with the manifest the collector really builds, retirement, share without a floor (unit S1a)."""

from __future__ import annotations

import pytest

from shared.tests.test_tag_binding_lost_links import F, T1, T2, T3, _links, _misfit, _kinds, _records, _run, _src
from tools.verifiers._tag_binding_core import evaluate

_SPEC_TEXT = "### FR-01.01 — Log in\n\n- (E) [AC01] Given a user, then x.\n- (E) [AC02] Given y, then z.\n\n### FR-01.02 — Other\n"


@pytest.mark.covers("FR-01.11/AC148")
def test_a_criterion_left_uncovered_is_seen_with_the_manifest_the_collector_really_builds():
    """The collector emits an `acs` node only for a criterion that still has a tag, so the criterion that lost its last
    test is absent from the head manifest: it is alive because the head SPEC still writes it."""
    base = [(T1, "FR-01.01/AC01"), (T2, "FR-01.01"), (T3, "FR-01.01/AC02")]
    head = [(T1, "FR-01.01"), (T2, "FR-01.01"), (T3, "FR-01.01/AC02")]  # T1 keeps FR-01.01 but drops AC01
    head_m = _links(*head)
    head_m["requirements"]["01::FR-01.01"]["spec_path"] = "spec.md"
    files = {F: _src("one", "two", "three"), "spec.md": _SPEC_TEXT}
    v = evaluate(_links(*base), head_m, {F}, lambda p, s: files.get(p, ""), [], set(), frozenset(), None, 1.0)
    assert _kinds(v) == [("lost-link", f"{T1}::FR-01.01/AC01"), ("lost-link-uncovered", "FR-01.01/AC01")]
    assert v.lost == [f"{T1}::FR-01.01/AC01"]  # a re-pointed criterion is a lost link of its own
    ok = evaluate(_links(*base), head_m, {F}, lambda p, s: files.get(p, ""), [_misfit(T1, "FR-01.01/AC01")], set(),
                  frozenset(), _records([(f"{T1}::FR-01.01/AC01", "accept")], [("deliberately-uncovered", "FR-01.01/AC01")]),
                  1.0)
    assert ok.findings == []


@pytest.mark.covers("FR-01.11/AC148")
def test_a_requirement_retired_the_standard_way_is_not_counted():
    """A retired requirement stays in the manifest as a node with status removed and no tests."""
    head_m = _links((T2, "FR-01.02"))
    head_m["requirements"]["01::FR-01.01"] = {"status": "removed", "tests": {}}
    files = {F: _src("two")}
    v = evaluate(_links((T1, "FR-01.01"), (T2, "FR-01.02")), head_m, {F}, lambda p, s: files.get(p, ""), [], set(),
                 frozenset(), None, 0.0)
    assert v.lost == [] and v.findings == []


@pytest.mark.covers("FR-01.11/AC148")
def test_share_has_no_minimum_count_two_lost_of_four_needs_the_operator_record():
    base = [(T1, "FR-01.01"), (T2, "FR-01.01"), (T3, "FR-01.02"), (T3, "FR-01.01")]
    head = [(T2, "FR-01.01"), (T3, "FR-01.02")]  # two of four lost = 50% > 10%
    src = _src("one", "two", "three")
    ex = [_misfit(T1, "FR-01.01"), _misfit(T3, "FR-01.01")]
    acc = _records([(f"{T1}::FR-01.01", "accept"), (f"{T3}::FR-01.01", "accept")])
    assert _kinds(_run(base, head, src, src, ex, acc, share=0.1)) == [("lost-link-share", "change")]
    rec = _records([(f"{T1}::FR-01.01", "accept"), (f"{T3}::FR-01.01", "accept")], [("lost-link-share", "change")])
    assert _run(base, head, src, src, ex, rec, share=0.1).findings == []


def _spec_manifest(*pairs, spec="spec.md"):
    m = _links(*pairs)
    for node in m["requirements"].values():
        node["spec_path"] = spec
    return m


@pytest.mark.covers("FR-01.11/AC148")
def test_an_unreadable_head_spec_fails_closed_instead_of_reading_as_no_criteria():
    from tools.verifiers._keystone_base_manifest import ReadError

    head_m = _spec_manifest((T1, "FR-01.01"), (T2, "FR-01.01"))
    files = {F: _src("one", "two")}

    def read(path, side):
        return None if path == "spec.md" else files.get(path, "")

    with pytest.raises(ReadError):
        evaluate(_links((T1, "FR-01.01/AC01"), (T2, "FR-01.01")), head_m, {F}, read, [], set(), frozenset(), None, 1.0)


@pytest.mark.covers("FR-01.11/AC148")
def test_a_retired_and_a_live_dropped_criterion_on_two_tests_list_only_the_live_one():
    spec = "### FR-01.01 — Log in\n\n- (E) [AC01] Given a user, then x.\n"  # AC09 is no longer written
    base = [(T1, "FR-01.01/AC09"), (T1, "FR-01.01"), (T2, "FR-01.01/AC01"), (T2, "FR-01.01")]
    head_m = _spec_manifest((T1, "FR-01.01"), (T2, "FR-01.01"))
    files = {F: _src("one", "two"), "spec.md": spec}
    v = evaluate(_links(*base), head_m, {F}, lambda p, s: files.get(p, ""), [], set(), frozenset(), None, 1.0)
    assert v.lost == [f"{T2}::FR-01.01/AC01"]
    assert ("lost-link", f"{T2}::FR-01.01/AC01") in _kinds(v)
    assert all("AC09" not in t for _k, t in _kinds(v))


@pytest.mark.covers("FR-01.11/AC148")
def test_the_spec_section_of_a_requirement_ends_at_the_next_heading_of_its_level_or_higher():
    from tools.verifiers._tag_binding_lost_links import _spec_criteria

    text = ("### FR-01.01 — Log in\n\n- (E) [AC01] x.\n\n#### Note\n\n- [AC02] still part of the requirement.\n\n"
            "## AC-Move-Map\n\n| [AC07] | moved |\n\n## Provenance\n\n[AC08]\n")
    assert _spec_criteria(text, "FR-01.01") == {"AC01", "AC02"}


@pytest.mark.covers("FR-01.11/AC148")
def test_several_criterion_drops_on_one_test_stay_under_the_share_when_criteria_are_in_the_denominator():
    crits = [f"FR-01.01/AC{n:02d}" for n in range(1, 21)]
    base = [(T1, "FR-01.01"), *((T1, c) for c in crits), (T2, "FR-01.01"), (T2, crits[0]), (T2, crits[1]), (T3, "FR-01.02")]
    head = [p for p in base if p not in {(T1, crits[0]), (T1, crits[1])}]  # T1 drops AC01 and AC02; T2 still carries both
    src = _src("one", "two", "three")
    lines = [f"{T1}::{crits[0]}", f"{T1}::{crits[1]}"]
    ex = [_misfit(T1, crits[0]), _misfit(T1, crits[1])]
    acc = _records([(ln, "accept") for ln in lines])
    v = _run(base, head, src, src, ex, acc, share=0.1)  # 2 lost of 3 links + 22 criterion links = 8% <= 10%
    assert v.lost == sorted(lines) and v.findings == []
    assert _kinds(_run(base, head, src, src, ex, acc, share=0.07)) == [("lost-link-share", "change")]
