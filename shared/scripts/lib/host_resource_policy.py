"""Admission policy for a single weighted pool of local test blocks."""

from collections import Counter


def choose_waiter(granted, waiting, *, capacity: int, now_ns: int, age_ns: int):
    """Choose under the pool mutex; an aged head can reserve incoming capacity."""
    if not waiting:
        return None
    usage = Counter()
    for entry in granted:
        usage[entry["group"]] += entry["weight"]
    available = capacity - sum(usage.values())
    head = min(waiting, key=lambda entry: entry["seq"])
    if now_ns - head["queued_ns"] >= age_ns:
        return head if head["weight"] <= available else None
    fitting = (entry for entry in waiting if entry["weight"] <= available)
    return min(fitting, key=lambda entry: (usage[entry["group"]], entry["seq"]), default=None)
