"""The ratchet rule on the SET of classed test ids (S1c): pure addition, pure removal, rename, swap, class change."""

from __future__ import annotations

import json

import pytest

from tools.verifiers._classed_baseline import Baseline, judge, parse_baseline

pytestmark = pytest.mark.covers("FR-01.11/AC151")

A, B, C = "tests/test_a.py::test_a", "tests/test_b.py::test_b", "tests/test_c.py::test_c"


def _b(classed: dict[str, str], moves=(), retired=None) -> Baseline:
    return Baseline({t: (label, f"why {t}") for t, label in classed.items()}, list(moves),
                    {t: f"why not {t}" for t in (retired or {})})


def test_an_unchanged_set_passes_without_a_word():
    problems, warnings = judge({A: "tooling"}, _b({A: "tooling"}), _b({A: "tooling"}))
    assert problems == [] and warnings == []


def test_a_pure_addition_needs_its_recorded_entry_and_is_shown():
    problems, warnings = judge({A: "tooling", B: "infra"}, _b({A: "tooling"}), _b({A: "tooling", B: "infra"}))
    assert problems == [] and any(w.startswith(f"{B} is newly classed") for w in warnings)
    unrecorded, _ = judge({A: "tooling", B: "infra"}, _b({A: "tooling"}), _b({A: "tooling"}))
    assert len(unrecorded) == 1 and unrecorded[0].startswith(f"{B} is classed at head but is not in the recorded set")
    assert f'"{B}": {{"class": "infra", "reason"' in unrecorded[0]  # the line to paste


def test_a_pure_removal_needs_a_retired_record():
    problems, _ = judge({}, _b({A: "tooling"}), _b({}))
    assert any("left the classed set without a record" in p for p in problems)
    ok, warnings = judge({}, _b({A: "tooling"}), _b({}, retired={A: 1}))
    assert ok == [] and any("left the classed set" in w for w in warnings)


def test_a_test_declassified_but_still_listed_fails():
    problems, _ = judge({}, _b({A: "tooling"}), _b({A: "tooling"}))
    assert any("no longer classed at head" in p for p in problems)


def test_a_rename_is_a_recorded_move_and_an_unrecorded_one_fails():
    move = [(A, B, "renamed with its subject")]
    ok, warnings = judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=move))
    assert ok == [] and any("recorded move" in w for w in warnings)
    bad, _ = judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}))
    assert bad and any("left the classed set without a record" in p for p in bad)


def test_a_move_cannot_change_the_class():
    move = [(A, B, "renamed")]
    problems, _ = judge({B: "infra"}, _b({A: "tooling"}), _b({B: "infra"}, moves=move))
    assert any("changes the class" in p for p in problems)


def test_a_swap_fails_even_with_both_records_and_an_equal_count():
    problems, _ = judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, retired={A: 1}))
    assert any("a swap keeps the number" in p for p in problems)


def test_a_changed_class_needs_a_rewritten_reason():
    base = Baseline({A: ("tooling", "same")}, [], {})
    problems, _ = judge({A: "infra"}, base, Baseline({A: ("infra", "same")}, [], {}))
    assert any("reason was not rewritten" in p for p in problems)
    assert judge({A: "infra"}, base, Baseline({A: ("infra", "now infra")}, [], {}))[0] == []


def test_the_recorded_class_must_be_the_honoured_class():
    problems, _ = judge({A: "tooling"}, _b({A: "infra"}), _b({A: "infra"}))
    assert any("is not the honoured class" in p for p in problems)


def test_history_in_the_file_is_not_judged_again():
    history = _b({A: "tooling"}, moves=[(C, B, "an earlier rename")], retired={C: 1})
    assert judge({A: "tooling"}, history, history) == ([], [])


@pytest.mark.parametrize("text, ok", [
    ("", True),
    ('{"version": 1, "classed": {}}', True),
    ("{not json", False),
    ('{"version": 2, "classed": {}}', False),
    ('{"version": 1, "classed": {"a.py::t": {"class": "tooling", "reason": "  "}}}', False),
    ('{"version": 1, "classed": {"a.py": {"class": "tooling", "reason": "r"}}}', False),
    ('{"version": 1, "classed": {}, "moves": [{"from": "a::x", "to": "b::x", "reason": ""}]}', False),
    ('{"version": 1, "classed": {}, "retired": {"a::x": {"reason": ""}}}', False),
])
def test_a_baseline_with_a_blank_reason_or_a_wrong_shape_is_refused(text, ok):
    baseline, problems = parse_baseline(text)
    assert (baseline is not None) is ok and bool(problems) is (not ok)


def test_an_unreadable_baseline_is_refused_not_read_as_empty():
    baseline, problems = parse_baseline(None)
    assert baseline is None and problems


def test_a_well_formed_baseline_round_trips():
    text = json.dumps({"version": 1, "classed": {A: {"class": "tooling", "reason": "r"}},
                       "moves": [{"from": B, "to": A, "reason": "m"}], "retired": {C: {"reason": "x"}}})
    baseline, problems = parse_baseline(text)
    assert problems == [] and baseline == Baseline({A: ("tooling", "r")}, [(B, A, "m")], {C: "x"})


def test_a_file_rename_is_a_move_like_a_test_rename():
    old, new = "tests/old_name.py::test_a", "tests/new_name.py::test_a"
    ok, _ = judge({new: "tooling"}, _b({old: "tooling"}), _b({new: "tooling"}, moves=[(old, new, "file renamed")]))
    assert ok == []


def test_a_move_is_one_to_one():
    problems, _ = judge({B: "tooling", C: "tooling"}, _b({A: "tooling"}),
                        _b({B: "tooling", C: "tooling"}, moves=[(A, B, "r"), (A, C, "r")]))
    assert any("one-to-one" in p for p in problems)


def test_a_move_between_unrelated_bodies_is_not_a_rename():
    move = [(A, B, "renamed")]
    problems, _ = judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=move), lambda old, new: False)
    assert any("the test body differs" in p for p in problems)
    assert any("left the classed set without a record" in p for p in problems)
    assert judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=move), lambda old, new: True)[0] == []


def test_an_old_retired_record_never_excuses_a_later_removal():
    history = _b({}, retired={A: 1})
    again = _b({A: "tooling"}, retired={A: 1})
    assert any("both classed and listed as retired" in p for p in judge({A: "tooling"}, history, again)[0])
    stale = judge({}, _b({A: "tooling"}, retired={A: 1}), _b({}, retired={A: 1}))[0]
    assert any("left the classed set without a record" in p for p in stale)
    assert judge({}, _b({A: "tooling"}), _b({}, retired={A: 1}))[0] == []


def test_a_historical_move_is_no_licence_for_a_later_rename():
    move = (A, B, "an earlier rename")
    base = Baseline({A: ("tooling", "r")}, [move], {})
    problems, _ = judge({B: "tooling"}, base, Baseline({B: ("tooling", "r")}, [move], {}))
    assert any("left the classed set without a record" in p for p in problems)
    fresh = (A, B, "renamed again, this change")
    assert judge({B: "tooling"}, base, Baseline({B: ("tooling", "r")}, [fresh], {}))[0] == []


def test_a_duplicated_move_record_is_read_once():
    move = (A, B, "renamed")
    assert judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=[move, move]))[0] == []


@pytest.mark.parametrize("text", [" \n", '{"version": 1, "classed": {}, "moves": {}}', '{"version": 1, "classed": {}, "retired": []}'])
def test_a_whitespace_only_or_mistyped_baseline_is_refused(text):
    baseline, problems = parse_baseline(text)
    assert baseline is None and problems


def test_a_move_whose_source_still_exists_is_not_a_rename():
    move = (A, B, "renamed")
    problems, _ = judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=[move]),
                        still_there=lambda test: test == A)
    assert any("still exists at head" in p for p in problems)
    assert judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=[move]), still_there=lambda _t: False)[0] == []


def test_a_move_onto_an_id_that_existed_at_the_merge_base_is_not_a_rename():
    move = (A, B, "renamed")
    existing = lambda test: test == B  # noqa: E731 - B was a (tagged or untagged) test at the merge-base
    problems, _ = judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=[move]), existed_at_base=existing)
    assert any("already existed at the merge-base" in p for p in problems)
    assert any("left the classed set without a record" in p for p in problems)  # and it excuses nothing
    assert judge({B: "tooling"}, _b({A: "tooling"}), _b({B: "tooling"}, moves=[move]), existed_at_base=lambda _t: False)[0] == []


def test_a_recorded_move_or_retirement_of_an_earlier_change_cannot_be_deleted():
    base = _b({A: "tooling"}, moves=[(C, B, "an earlier rename")], retired={C: 1})
    dropped_move = judge({A: "tooling"}, base, _b({A: "tooling"}, retired={C: 1}))[0]
    assert any(f"move {C} -> {B} is recorded at the merge-base but missing at head" in p for p in dropped_move)
    dropped_retired = judge({A: "tooling"}, base, _b({A: "tooling"}, moves=[(C, B, "an earlier rename")]))[0]
    assert any(f"{C} is recorded as retired at the merge-base but its record is missing" in p for p in dropped_retired)
    assert judge({A: "tooling"}, base, base) == ([], [])
    # a retired id that is classed again takes its record out, as the rule above demands
    again = judge({A: "tooling", C: "tooling"}, _b({A: "tooling"}, retired={C: 1}), _b({A: "tooling", C: "tooling"}))[0]
    assert not any("missing at head" in p for p in again)


def test_a_base_baseline_that_missed_a_honoured_test_fails_when_it_is_gone_or_reclassed_at_head():
    base = _b({B: "tooling"})  # the base baseline never listed A, which the code honoured at the merge-base
    gone = judge({B: "tooling"}, base, _b({B: "tooling"}), honoured_base={A: "tooling", B: "tooling"})[0]
    assert any(p.startswith(A) and "baseline out of sync at the merge-base" in p for p in gone)
    reclassed = judge({A: "infra", B: "tooling"}, base, _b({A: "infra", B: "tooling"}),
                      honoured_base={A: "tooling", B: "tooling"})[0]
    assert any(p.startswith(A) and "out of sync" in p for p in reclassed)
    kept = judge({A: "tooling", B: "tooling"}, base, _b({A: "tooling", B: "tooling"}),
                 honoured_base={A: "tooling", B: "tooling"})[0]
    assert not any("out of sync" in p for p in kept)


def test_the_bootstrap_baseline_must_keep_or_retire_what_the_merge_base_honoured():
    base = _b({})
    lost = judge({}, base, _b({}), honoured_base={A: "tooling"})[0]
    assert any(p.startswith(A) and "no baseline at the merge-base" in p for p in lost)
    assert not any("no baseline at the merge-base" in p
                   for p in judge({A: "tooling"}, base, _b({A: "tooling"}), honoured_base={A: "tooling"})[0])
    assert not any("no baseline at the merge-base" in p
                   for p in judge({}, base, _b({}, retired={A: 1}), honoured_base={A: "tooling"})[0])


def test_a_test_honoured_at_base_but_missing_from_the_base_baseline_may_be_retired_or_moved_in_the_same_change():
    base = _b({B: "tooling"})  # the base baseline never listed A (a catalog entry added in an earlier change)
    honoured_base = {A: "tooling", B: "tooling"}
    retired = judge({B: "tooling"}, base, _b({B: "tooling"}, retired={A: "no longer a harness probe"}), honoured_base=honoured_base)[0]
    assert not any("out of sync" in p for p in retired)
    stale = judge({B: "tooling"}, _b({B: "tooling"}, retired={A: "old"}), _b({B: "tooling"}, retired={A: "old"}),
                  honoured_base=honoured_base)[0]
    assert any(p.startswith(A) and "out of sync" in p for p in stale)  # an unchanged record is history, no licence
    c = "tests/c.py::test_c"
    move = (A, c, "renamed")
    moved = judge({c: "tooling", B: "tooling"}, base, _b({c: "tooling", B: "tooling"}, moves=[move]),
                  same_body=lambda _o, _n: True, still_there=lambda _t: False, existed_at_base=lambda _t: False,
                  honoured_base=honoured_base)[0]
    assert not any("out of sync" in p for p in moved)
    unrelated = judge({c: "tooling", B: "tooling"}, base, _b({c: "tooling", B: "tooling"}, moves=[move]),
                      same_body=lambda _o, _n: False, honoured_base=honoured_base)[0]
    assert any(p.startswith(A) and "out of sync" in p for p in unrelated)


def test_a_bootstrap_move_away_is_validated_like_any_move():
    c = "tests/c.py::test_c"
    move = (A, c, "renamed")
    honoured_base = {A: "tooling"}
    ok = judge({c: "tooling"}, _b({}), _b({c: "tooling"}, moves=[move]), same_body=lambda _o, _n: True,
               still_there=lambda _t: False, existed_at_base=lambda _t: False, honoured_base=honoured_base)[0]
    assert not any("no baseline at the merge-base" in p for p in ok)
    ghost = judge({}, _b({}), _b({}, moves=[move]), honoured_base=honoured_base)[0]  # the target does not exist
    assert any(p.startswith(A) and "no baseline at the merge-base" in p for p in ghost)
    other_class = judge({c: "infra"}, _b({}), _b({c: "infra"}, moves=[move]), honoured_base=honoured_base)[0]
    assert any(p.startswith(A) and "no baseline at the merge-base" in p for p in other_class)
    body = judge({c: "tooling"}, _b({}), _b({c: "tooling"}, moves=[move]), same_body=lambda _o, _n: False,
                 honoured_base=honoured_base)[0]
    assert any(p.startswith(A) and "no baseline at the merge-base" in p for p in body)
    there = judge({c: "tooling"}, _b({}), _b({c: "tooling"}, moves=[move]), still_there=lambda t: t == A,
                  honoured_base=honoured_base)[0]
    assert any(p.startswith(A) and "no baseline at the merge-base" in p for p in there)
