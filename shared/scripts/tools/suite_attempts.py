"""Shared coordination for concurrently supervised test commands."""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager


def map_attempts(run, inputs, *, width, cancel):
    pool = ThreadPoolExecutor(max_workers=width)
    try:
        futures = [pool.submit(run, item) for item in inputs]
        for future in as_completed(futures):
            future.result()  # observe a later failure even if an earlier worker is blocked
        return [future.result() for future in futures]
    except BaseException:
        # Notify both pool waiters and running children before joining them.
        cancel.set()
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def active_seconds(intervals):
    """Elapsed time with at least one command running; count overlap once."""
    total = 0.0
    end = float('-inf')
    for start, stop in sorted(intervals):
        total += max(0.0, stop - max(start, end))
        end = max(end, stop)
    return total


class AttemptActivity:
    """Record concurrent admissions without counting their overlaps twice."""

    def __init__(self):
        self.waits = []
        self.active = []

    @contextmanager
    def track(self, slot):
        queued = time.monotonic()
        admitted = None
        try:
            with slot as grant:
                admitted = time.monotonic()
                try:
                    yield grant
                finally:
                    self.active.append((admitted, time.monotonic()))
        finally:
            self.waits.append((queued, admitted if admitted is not None else time.monotonic()))

    def timing_extra(self):
        active = active_seconds(self.active)
        wait_only = active_seconds(self.waits + self.active) - active
        return {"admission": "per-attempt", "admitted_wall_ms": int(active * 1000),
                "queue_only_wall_ms": max(0, int(wait_only * 1000))}
