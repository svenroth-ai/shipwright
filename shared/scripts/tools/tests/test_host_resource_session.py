"""Real launch, cancellation, and recovery for the Linux/WSL block lease."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.lib import host_resource_session as scopes
from scripts.lib.host_resource_lease import HostLeaseError, host_resource_lease

pytestmark = pytest.mark.covers("FR-01.31/AC67")

_SHARED = str(Path(__file__).resolve().parents[3])
_OWNER = r'''
import os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from scripts.lib.host_resource_lease import host_resource_lease
from scripts.tools.suite_process import run_process
root, point = Path(sys.argv[2]), sys.argv[3]
with host_resource_lease(root, lease_root=root / "pool", resource="f0-cpu",
                         capacity=1, weight=1, owner="crash-owner", host_wide=True) as grant:
    def register(scope):
        grant.track_scope(scope)
        (root / "scope").write_text(scope)
        if point == "launch":
            time.sleep(60)
    inner = "import os, time; from pathlib import Path; Path('worker').write_text(str(os.getpid())); time.sleep(60)"
    code = "import subprocess, sys; subprocess.run([sys.executable, '-c', sys.argv[1]])"
    run_process([sys.executable, "-c", code, inner], cwd=root, env=os.environ.copy(),
                log_path=root / "log", timeout=60, scope_slot=(grant.ticket, register))
'''


def _await_marker(proc, path):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if path.is_file() and (value := path.read_text(encoding="utf-8")):
            return value
        assert proc.poll() is None, f"lease owner exited before {path.name}"
        time.sleep(.02)
    raise AssertionError(f"lease owner did not reach {path.name}")


def test_another_cgroup_view_cannot_prove_drain(tmp_path, monkeypatch):
    ticket = "a" * 32
    monkeypatch.setattr(scopes, "_CGROUP", tmp_path)
    monkeypatch.setattr(scopes, "cgroup_view", lambda: "current-view")
    scope = f"/user.slice/{scopes.unit_name(ticket)}"
    with pytest.raises(HostLeaseError, match="another cgroup view"):
        scopes.empty_after_stop(scope, ticket, view="other-view")
    assert scopes.empty_after_stop(scope, ticket, view="current-view")


def test_previous_boot_is_drained_without_signalling(tmp_path, monkeypatch):
    ticket = "a" * 32
    scope = f"/user.slice/{scopes.unit_name(ticket)}"
    current = "11111111-1111-1111-1111-111111111111:1:2:3:4"
    previous = "22222222-2222-2222-2222-222222222222:1:2:3:4"
    monkeypatch.setattr(scopes, "cgroup_view", lambda: current)
    events = tmp_path / scope.lstrip("/") / "cgroup.events"
    events.parent.mkdir(parents=True)
    events.write_text("populated 1\n", encoding="ascii")
    monkeypatch.setattr(scopes, "_CGROUP", tmp_path)
    monkeypatch.setattr(scopes.subprocess, "run", lambda *_a, **_kw: pytest.fail("must not signal"))
    assert scopes.empty_after_stop(scope, ticket, view=previous)
    with pytest.raises(HostLeaseError, match="another cgroup view"):
        scopes.empty_after_stop(scope, ticket, view=current[:-1] + "5")


@pytest.mark.parametrize("drained", [True, False])
def test_rejected_scope_stop_requires_kernel_proof_of_drain(tmp_path, monkeypatch, drained):
    ticket = "a" * 32
    scope = f"/user.slice/{scopes.unit_name(ticket)}"
    events = tmp_path / scope.lstrip("/") / "cgroup.events"
    events.parent.mkdir(parents=True)
    events.write_text("populated 1\n", encoding="ascii")
    monkeypatch.setattr(scopes, "_CGROUP", tmp_path)
    monkeypatch.setattr(scopes, "manager_env", dict)

    def stop(argv, **kwargs):
        if drained:
            events.unlink()
        return subprocess.CompletedProcess(argv, 1)

    monkeypatch.setattr(scopes.subprocess, "run", stop)
    if drained:
        assert scopes.empty_after_stop(scope, ticket)
    else:
        with pytest.raises(HostLeaseError, match="capacity is still reserved"):
            scopes.empty_after_stop(scope, ticket)


@pytest.mark.skipif(sys.platform != "linux" or not scopes.manager_ready(),
                    reason="requires a Linux user manager and cgroup v2")
@pytest.mark.parametrize("point", ["launch", "running"])
def test_controller_death_releases_only_after_the_owned_session_stops(tmp_path, point, monkeypatch):
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    monkeypatch.delenv("DBUS_SESSION_BUS_ADDRESS", raising=False)
    assert scopes.capable()
    with subprocess.Popen([sys.executable, "-c", _OWNER, _SHARED, str(tmp_path), point]) as proc:
        try:
            scope = _await_marker(proc, tmp_path / "scope")
            if point == "running":
                _await_marker(proc, tmp_path / "worker")
            proc.kill()
            proc.wait(timeout=5)

            expiry = time.monotonic() + 5
            with host_resource_lease(tmp_path, lease_root=tmp_path / "pool", resource="f0-cpu",
                                     capacity=1, weight=1, owner="successor", host_wide=True,
                                     poll_seconds=.01, cancelled=lambda: time.monotonic() >= expiry):
                events = Path("/sys/fs/cgroup") / scope.lstrip("/") / "cgroup.events"
                try:
                    state = events.read_text(encoding="ascii")
                except FileNotFoundError:
                    pass  # the kernel refuses to remove a populated cgroup
                else:
                    assert "populated 0" in state.splitlines()
            if point == "launch":
                assert not (tmp_path / "worker").exists()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
