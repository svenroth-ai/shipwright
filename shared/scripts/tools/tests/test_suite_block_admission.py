"""The F0 attempt, not the report or suite verdict, owns its host grant."""

import io
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.tools import run_test_suite as runner, suite_host_resources as resources
from scripts.tools.suite_process import ProcessResult


@pytest.mark.covers("FR-01.31/AC65", "FR-01.31/AC67")
def test_each_attempt_acquires_before_launch_and_releases_before_report(tmp_path, monkeypatch):
    events = []

    @contextmanager
    def admission(unit, weight, cancel):
        events.append(("acquire", unit.id, weight))
        yield SimpleNamespace(ticket="ticket", track_scope=object())
        events.append(("release", unit.id, weight))

    def launch(argv, *, cwd, env, log_path, timeout, cancel_event, scope_slot):
        assert events[-1][0] == "acquire"
        assert scope_slot[0] == "ticket"
        assert timeout == 17
        assert env[runner.F0_LEASE_HELD] == "f0-unit:2"
        events.append(("process", cwd.name))
        return ProcessResult(0, "", .01, False)

    reported = runner.Path.exists

    def exists(path):
        if path.name == "r.xml":
            assert events[-1][0] == "release"
        return reported(path)

    monkeypatch.setattr(runner, "_run_process", launch)
    monkeypatch.setattr(runner.Path, "exists", exists)
    unit = runner.Unit(id="root", cwd=".", target="tests")
    for name in ("initial", "retry"):
        runner._exec(unit, tmp_path, 2, tmp_path / name, timeout=17, admission=admission)
    assert [event[0] for event in events] == ["acquire", "process", "release"] * 2


@pytest.mark.covers("FR-01.31/AC65", "FR-01.31/AC67")
def test_auxiliary_slot_releases_before_output_is_consumed(tmp_path, monkeypatch):
    from scripts.tools import suite_process

    held = False
    track = object()

    @contextmanager
    def acquire(*_args, **_kwargs):
        nonlocal held
        held = True
        try:
            yield resources.LeaseGrant(1, 2, "aux-ticket", .01, track)
        finally:
            held = False

    def launch(_argv, *, streams, scope_slot, timeout, env, **_kwargs):
        assert held and scope_slot == ("aux-ticket", track)
        assert timeout == 17 and env[resources.F0_LEASE_HELD] == "aux-test:1"
        streams[0].write(b"test report")
        streams[1].write(b"diagnostics")
        return ProcessResult(0, "", .01, False)

    monkeypatch.setattr(resources, "heavy_test_slot", acquire)
    monkeypatch.setattr(suite_process, "run_process", launch)
    result = resources.run_scoped_test(["pytest"], cwd=tmp_path, purpose="verify",
                                       capture=True, timeout=17)
    assert not held and (result.stdout, result.stderr) == ("test report", "diagnostics")


@pytest.mark.covers("FR-01.31/AC65", "FR-01.31/AC67")
@pytest.mark.skipif(sys.platform != "linux" or not resources.manager_ready(),
                    reason="requires a Linux systemd user manager and cgroup v2")
def test_real_f0_cancellation_unblocks_auxiliary_in_another_root(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    ready = first / "started"
    output = io.StringIO()
    cancel = Event()
    monkeypatch.delenv(resources.F0_LEASE_HELD, raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(resources, "hardware_cpu_budget", lambda: 1)
    original = resources.host_resource_lease
    monkeypatch.setattr(resources, "host_resource_lease", lambda *a, **kw: original(
        *a, **kw, lease_root=tmp_path / "pool", stream=output, poll_seconds=.02))
    child = "from pathlib import Path; import time; Path('started').touch(); time.sleep(20)"
    monkeypatch.setattr(runner, "build_command", lambda *a: [sys.executable, "-c", child])
    admission = runner._block_admission(first, "f0-fixture", runner.AttemptActivity())
    unit = runner.Unit(id="root", cwd=".", target="tests")

    def wait_for(predicate, future):
        deadline = time.monotonic() + 10
        while not predicate():
            assert not future.done(), future.result()
            assert time.monotonic() < deadline, "private test pool did not reach the expected state"
            time.sleep(.02)

    with ThreadPoolExecutor(2) as pool:
        primary = pool.submit(runner._exec, unit, first, None, first / "try", 25, cancel, admission=admission)
        try:
            wait_for(ready.exists, primary)
            follower = pool.submit(resources.run_scoped_test, [sys.executable, "-c", "print('auxiliary')"],
                                   cwd=second, purpose="probe", capture=True, timeout=5)
            wait_for(lambda: "lease waiting:" in output.getvalue(), follower)
        finally:
            cancel.set()
        assert primary.result(timeout=15)[-1]
        assert follower.result(timeout=15).stdout.strip() == "auxiliary"
