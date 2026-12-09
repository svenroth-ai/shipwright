"""Lost links: criterion coverage with the manifest the collector really builds, retirement, share floor (unit S1a)."""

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
    v = evaluate(_links(*base), head_m, {F}, lambda p, s: files.get(p, ""), [], set(), frozenset(), None, (1.0, 0))
    assert _kinds(v) == [("lost-link", f"{T1}::FR-01.01/AC01"), ("lost-link-uncovered", "FR-01.01/AC01")]
    assert v.lost == [f"{T1}::FR-01.01/AC01"]  # a re-pointed criterion is a lost link of its own
    ok = evaluate(_links(*base), head_m, {F}, lambda p, s: files.get(p, ""), [_misfit(T1, "FR-01.01/AC01")], set(),
                  frozenset(), _records([(f"{T1}::FR-01.01/AC01", "accept")], [("deliberately-uncovered", "FR-01.01/AC01")]),
                  (1.0, 0))
    assert ok.findings == []


@pytest.mark.covers("FR-01.11/AC148")
def test_a_requirement_retired_the_standard_way_is_not_counted():
    """A retired requirement stays in the manifest as a node with status removed and no tests."""
    head_m = _links((T2, "FR-01.02"))
    head_m["requirements"]["01::FR-01.01"] = {"status": "removed", "tests": {}}
    files = {F: _src("two")}
    v = evaluate(_links((T1, "FR-01.01"), (T2, "FR-01.02")), head_m, {F}, lambda p, s: files.get(p, ""), [], set(),
                 frozenset(), None, (0.0, 0))
    assert v.lost == [] and v.findings == []


@pytest.mark.covers("FR-01.11/AC148")
def test_share_floor_one_correction_in_a_small_repo_needs_no_operator_record():
    base = [(T1, "FR-01.01"), (T2, "FR-01.01"), (T3, "FR-01.02")]
    head = [(T2, "FR-01.01"), (T3, "FR-01.02")]  # one of three lost = 33%
    src = _src("one", "two", "three")
    ex, acc = [_misfit(T1, "FR-01.01")], _records([(f"{T1}::FR-01.01", "accept")])
    assert _run(base, head, src, src, ex, acc, share=(0.1, 3)).findings == []
    assert _kinds(_run(base, head, src, src, ex, acc, share=(0.1, 1))) == [("lost-link-share", "change")]
