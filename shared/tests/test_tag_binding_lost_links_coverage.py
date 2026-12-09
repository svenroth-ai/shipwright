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


_BOLD_SPEC = ("### Acceptance Criteria\n\n**FR-01.01: Log in**\n- [ ] (E) [AC01] Given a user, then x.\n"
              "- [ ] (E) [AC02] Given y, then z.\n\n**FR-01.02: Other**\n- [ ] (E) [AC01] Given q, then r.\n\n"
              "## AC-Move-Map\n\n| [AC07] | moved |\n")


def _evaluate_with_spec(base, head, spec, exemptions=(), records=None, share=1.0):
    head_m = _spec_manifest(*head)
    files = {F: _src("one", "two", "three"), "spec.md": spec}
    return evaluate(_links(*base), head_m, {F}, lambda p, s: files.get(p, ""), list(exemptions), set(), frozenset(),
                    records, share)


@pytest.mark.covers("FR-01.11/AC148")
def test_a_bold_anchored_spec_still_shows_the_criterion_that_lost_its_last_test():
    """The /shipwright-project template writes `**FR-xx.yy: Name**` labels, not headings."""
    from tools.verifiers._tag_binding_lost_links import _spec_criteria

    assert _spec_criteria(_BOLD_SPEC, "FR-01.01") == {"AC01", "AC02"}  # not AC07 of the move map, not FR-01.02's AC01
    v = _evaluate_with_spec([(T1, "FR-01.01/AC01"), (T1, "FR-01.01"), (T2, "FR-01.01")],
                            [(T1, "FR-01.01"), (T2, "FR-01.01")], _BOLD_SPEC)
    assert ("lost-link-uncovered", "FR-01.01/AC01") in _kinds(v)


@pytest.mark.covers("FR-01.11/AC148")
def test_a_spec_that_names_the_requirement_twice_pools_both_blocks():
    from tools.verifiers._tag_binding_lost_links import _spec_criteria

    spec = ("### FR-01.01 — Log in\n\n- (E) [AC01] Given a user, then x.\n\n"
            "**FR-01.01: Log in (addendum)**\n- [ ] (E) [AC02] Given y, then z.\n")
    assert _spec_criteria(spec, "FR-01.01") == {"AC01", "AC02"}
    v = _evaluate_with_spec([(T1, "FR-01.01/AC02"), (T1, "FR-01.01"), (T2, "FR-01.01")],
                            [(T1, "FR-01.01"), (T2, "FR-01.01")], spec)
    assert ("lost-link-uncovered", "FR-01.01/AC02") in _kinds(v)


@pytest.mark.covers("FR-01.11/AC148")
def test_an_untrustworthy_marker_in_the_head_spec_fails_closed():
    from tools.verifiers._keystone_base_manifest import ReadError
    from tools.verifiers._tag_binding_lost_links import _spec_criteria

    with pytest.raises(ReadError):
        _spec_criteria("### FR-01.01 — x\n\n- [AC7] not canonical.\n", "FR-01.01")


@pytest.mark.covers("FR-01.11/AC148")
def test_an_empty_head_spec_fails_closed_instead_of_reading_as_no_criteria():
    from tools.verifiers._keystone_base_manifest import ReadError

    with pytest.raises(ReadError):
        _evaluate_with_spec([(T1, "FR-01.01/AC01"), (T2, "FR-01.01")], [(T1, "FR-01.01"), (T2, "FR-01.01")], "")


@pytest.mark.covers("FR-01.11/AC148")
def test_two_deleted_tests_with_two_criteria_each_count_in_the_unit_of_the_denominator():
    """20 tests, each FR-01.01 + AC01 + AC02 = 60 links. Two tests deleted = 2 x (1 pair + 2 criteria) = 6 lost = 10.0%."""
    names = [f"t{n:02d}" for n in range(20)]
    ids = [f"{F}::test_{n}" for n in names]
    units = ("FR-01.01", "FR-01.01/AC01", "FR-01.01/AC02")
    base = [(t, u) for t in ids for u in units]
    head = [(t, u) for t in ids[2:] for u in units]
    src = _src(*names)
    head_src = _src(*names[2:])
    exemptions = [_misfit(t, u) for t in ids[:2] for u in units[:1]]
    acc = _records([(f"{t}::{units[0]}", "accept") for t in ids[:2]])
    at = _run(base, head, src, head_src, exemptions, acc, share=0.10)  # equal share passes
    assert ("lost-link-share", "change") not in _kinds(at)
    over = _run(base, head, src, head_src, exemptions, acc, share=0.09)
    assert ("lost-link-share", "change") in _kinds(over)
    msg = next(w for k, _t, w in over.findings if k == "lost-link-share")
    assert msg.startswith("6 of 60 merge-base links are lost")


@pytest.mark.covers("FR-01.11/AC148")
def test_a_move_keeps_only_the_criteria_still_alive_at_head():
    """AC09 is retired at head: the renamed test need not carry it, the same way a dropped AC09 is no loss."""
    spec = "### FR-01.01 — Log in\n\n- (E) [AC01] Given a user, then x.\n"
    new = f"{F}::test_uno"
    moved_src = _src("one", "two").replace("def test_one", "def test_uno")
    v = _evaluate_with_spec_src([(T1, "FR-01.01/AC09"), (T1, "FR-01.01"), (T2, "FR-01.01")],
                               [(new, "FR-01.01"), (T2, "FR-01.01")], spec, moved_src)
    assert v.lost == []


def _evaluate_with_spec_src(base, head, spec, head_src):
    head_m = _spec_manifest(*head)
    base_files = {F: _src("one", "two"), "spec.md": spec}
    head_files = {F: head_src, "spec.md": spec}
    return evaluate(_links(*base), head_m, {F}, lambda p, s: (base_files if s == "base" else head_files).get(p, ""),
                    [], set(), frozenset(), None, 1.0)
