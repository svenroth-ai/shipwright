"""Host-wide grants: the real queue, isolated from the operator's pool."""

from __future__ import annotations

import io
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.lib import host_resource_lease as leases
from scripts.lib.host_resource_lease import HostLeaseError, LeaseCancelled, host_resource_lease


def _lease(root, pool, owner, weight, **kwargs):
    return host_resource_lease(root, lease_root=pool, resource="f0-cpu", capacity=4,
                               owner=owner, weight=weight, host_wide=True,
                               poll_seconds=.01, **kwargs)


def _wait_for_queue(stream, contender):
    deadline = time.monotonic() + 10
    while "lease waiting:" not in stream.getvalue():
        if contender.done():
            contender.result()
            raise AssertionError("contender ran before it queued")
        assert time.monotonic() < deadline, "contender did not announce its wait"
        time.sleep(.01)


@pytest.mark.covers("FR-01.31/AC65", "FR-01.31/AC66", "FR-01.31/AC67")
def test_independent_roots_backfill_then_release_capacity(tmp_path):
    large_queued = io.StringIO()
    stop = threading.Event()
    pool = tmp_path / "leases"

    def contend(root, weight, stream):
        with _lease(tmp_path / root, pool, root, weight, stream=stream, cancelled=stop.is_set):
            return root

    with ThreadPoolExecutor(max_workers=2) as threads:
        try:
            with _lease(tmp_path / "first", pool, "first", 3):
                large = threads.submit(contend, "large", 4, large_queued)
                _wait_for_queue(large_queued, large)
                small = threads.submit(contend, "small", 1, io.StringIO())
                assert small.result(timeout=5) == "small"
                assert not large.done()
            assert large.result(timeout=5) == "large"
        finally:
            stop.set()


@pytest.mark.covers("FR-01.31/AC67")
def test_waiting_cancellation_removes_request(tmp_path):
    queued = io.StringIO()
    stop = threading.Event()
    pool = tmp_path / "leases"

    def contend():
        with _lease(tmp_path / "waiting", pool, "waiting", 4, stream=queued, cancelled=stop.is_set):
            raise AssertionError("cancelled waiter granted capacity")

    with ThreadPoolExecutor(max_workers=1) as threads:
        with _lease(tmp_path / "holder", pool, "holder", 4):
            waiting = threads.submit(contend)
            try:
                _wait_for_queue(queued, waiting)
            finally:
                stop.set()
            with pytest.raises(LeaseCancelled):
                waiting.result(timeout=5)
    with _lease(tmp_path / "next", pool, "next", 4) as grant:
        assert grant.weight == 4


@pytest.mark.covers("FR-01.31/AC65")
@pytest.mark.skipif(sys.platform != "linux", reason="systemd user-manager runtime is Linux-specific")
def test_private_temp_roots_do_not_split_the_linux_pool(tmp_path, monkeypatch):
    runtime = tmp_path / "manager-runtime"
    monkeypatch.setattr(leases, "user_runtime", lambda: runtime)
    locations = []
    for name in ("first", "second"):
        private = tmp_path / name
        monkeypatch.setenv("TMPDIR", str(private))
        monkeypatch.setenv("XDG_RUNTIME_DIR", str(private))
        monkeypatch.setattr(leases, "_posix_shared_temp_root", lambda: private)
        locations.append(leases._private_location(host_wide=True))
    assert locations == [(runtime / "shipwright/host-leases-v2", runtime, False)] * 2


@pytest.mark.covers("FR-01.31/AC65")
def test_new_pool_refuses_a_live_legacy_cpu_request(tmp_path, monkeypatch):
    monkeypatch.setattr(leases, "repository_identity", lambda root: "a" * 24 if root == tmp_path else "b" * 24)
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(leases, "_posix_shared_temp_root", lambda: tmp_path / "legacy-temp")
    monkeypatch.setattr(leases, "user_runtime", lambda: tmp_path / "canonical-runtime")
    monkeypatch.setattr(leases, "_private_location", lambda *, host_wide=False: (
        tmp_path / ("new" if host_wide else "old"), tmp_path, False))
    options = dict(resource="f0-cpu", capacity=4, weight=1, owner="legacy")
    with host_resource_lease(tmp_path, **options):
        with pytest.raises(HostLeaseError, match="older F0 CPU request is live"):
            with host_resource_lease(tmp_path / "another-repo", host_wide=True, **options):
                raise AssertionError("granted during incompatible cutover")
    with host_resource_lease(tmp_path, host_wide=True, **options) as grant:
        assert grant.weight == 1


@pytest.mark.covers("FR-01.31/AC67")
@pytest.mark.skipif(sys.platform != "linux", reason="Linux scopes")
@pytest.mark.parametrize("interrupted", [False, True])
def test_unproven_scope_preserves_only_its_share(tmp_path, monkeypatch, interrupted):
    from types import SimpleNamespace

    from scripts.lib import host_resource_state as state
    from scripts.lib.host_resource_session import unit_name

    pool = tmp_path / "leases"
    drained = False

    def probe(*_args, **_kwargs):
        if not drained:
            raise HostLeaseError("population unavailable")
        return True

    monkeypatch.setattr(leases, "empty_after_stop", probe)
    monkeypatch.setattr(state, "empty_after_stop", probe)
    monkeypatch.setattr(leases, "cgroup_view", lambda: "0" * 36 + ":1:2:3:4")
    clock = iter(range(0, 1000, 11))
    monkeypatch.setattr(state, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    expected = KeyboardInterrupt if interrupted else HostLeaseError
    with pytest.raises(expected) as error:
        with _lease(tmp_path, pool, "abandoned", 3) as grant:
            grant.track_scope("/user.slice/" + unit_name(grant.ticket))
            if interrupted:
                raise KeyboardInterrupt("original interruption")
    if interrupted:
        assert str(error.value) == "original interruption"
        assert any("population unavailable" in note for note in error.value.__notes__)
    with _lease(tmp_path, pool, "small", 1) as small:
        assert small.weight == 1
    with pytest.raises(HostLeaseError, match="only 1/4"):
        with _lease(tmp_path, pool, "large", 4):
            raise AssertionError("capacity was reused without proof")
    drained = True
    with _lease(tmp_path, pool, "recovered", 4) as large:
        assert large.weight == 4
