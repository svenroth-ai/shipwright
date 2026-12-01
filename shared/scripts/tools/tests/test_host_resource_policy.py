"""Contract of the fair test-block admission policy, independent of wall clocks."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.lib.host_resource_policy import choose_waiter

pytestmark = pytest.mark.covers("FR-01.11/AC66")


def _entry(seq, weight, group, *, queued_ns=0):
    return {"ticket": f"ticket-{seq}", "seq": seq, "weight": weight,
            "group": group, "queued_ns": queued_ns}


def _next(granted, waiting, *, now_ns=2):
    return choose_waiter(granted, waiting, capacity=10, now_ns=now_ns, age_ns=10)


def test_small_request_can_backfill_free_capacity():
    big, small = _entry(2, 8, "wide-b"), _entry(3, 1, "short")
    assert _next([_entry(1, 7, "wide-a")], [big, small]) is small


def test_aged_request_reserves_capacity_then_beats_continuous_small_arrivals():
    big = _entry(2, 8, "wide-b")
    small = _entry(3, 1, "short", queued_ns=9)
    assert _next([_entry(1, 7, "wide-a")], [big, small], now_ns=10) is None
    assert _next([_entry(1, 2, "wide-a")], [big, small], now_ns=11) is big


def test_new_invocation_gets_a_turn_ahead_of_an_active_runs_shards():
    active = [_entry(1, 2, "wide-a"), _entry(2, 2, "wide-a")]
    waits = [_entry(3, 1, "wide-a"), _entry(4, 1, "wide-a"), _entry(5, 1, "short")]
    assert _next(active, waits) is waits[-1]


def test_rotates_toward_the_invocation_with_the_least_granted_weight():
    active = [_entry(1, 3, "wide-a"), _entry(2, 1, "wide-b")]
    waits = [_entry(3, 2, "wide-a"), _entry(4, 2, "wide-b")]
    assert _next(active, waits) is waits[-1]


def test_breaks_equal_shares_in_ticket_order_even_if_inputs_are_unordered():
    oldest, newest = _entry(1, 1, "wide-a"), _entry(2, 1, "wide-b")
    assert _next([], [newest, oldest]) is oldest


def test_never_admits_when_no_request_fits_or_none_wait():
    full = _entry(1, 10, "wide-a")
    assert _next([full], [_entry(2, 1, "short")]) is None
    assert _next([], []) is None
