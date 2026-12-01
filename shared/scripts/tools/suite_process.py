"""F0 attempt supervision: bounded output and platform-specific process cleanup."""

from __future__ import annotations

import contextlib
import os
import select
import signal
import subprocess  # nosec B404 - caller supplies validated argv, always shell=False
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from scripts.lib.host_resource_session import empty_after_stop, manager_env, scope_argv, scope_for_process
from scripts.tools.suite_windows_job import WindowsJob

RC_TIMEOUT = 124
RC_CANCELLED = 130
DEFAULT_TAIL_BYTES = 64 * 1024
_POLL_SECONDS = 0.05


@dataclass(frozen=True)
class ProcessResult:
    returncode: int
    tail: str
    seconds: float
    truncated: bool
    timed_out: bool = False
    cancelled: bool = False


class _BoundedCapture:
    """Thread-safe byte tail; total memory and persisted disk are both capped."""

    def __init__(self, cap: int) -> None:
        self.cap = max(1, int(cap))
        self._tail = bytearray()
        self._total = 0
        self._lock = threading.Lock()

    def append(self, chunk: bytes) -> None:
        with self._lock:
            self._total += len(chunk)
            self._tail.extend(chunk)
            if len(self._tail) > self.cap:
                del self._tail[:-self.cap]

    def snapshot(self) -> tuple[bytes, bool]:
        with self._lock:
            return bytes(self._tail), self._total > self.cap


def _drain_output(pipe, capture: _BoundedCapture, stop: threading.Event | None = None) -> None:
    try:
        if stop is None:
            while chunk := pipe.read(16 * 1024):
                capture.append(chunk)
        else:
            fd = pipe.fileno()
            poller = select.poll()
            poller.register(fd, select.POLLIN)
            while not stop.is_set():
                if poller.poll(int(_POLL_SECONDS * 1000)):
                    chunk = os.read(fd, 16 * 1024)
                    if not chunk:
                        break
                    capture.append(chunk)
    except OSError:
        pass


def _capture_output(pipe, capture: _BoundedCapture, stop: threading.Event) -> None:
    # The reader exclusively owns the stream, even when a descendant still holds
    # its write end. The supervisor must never close a buffered read from another thread.
    with pipe:
        _drain_output(pipe, capture, stop if os.name != "nt" else None)


def read_output_tail(path: Path, cap: int = DEFAULT_TAIL_BYTES) -> tuple[str, bool]:
    """Read a deterministic byte tail after an interrupted supervisor unwound."""
    cap = max(1, int(cap))
    try:
        size = path.stat().st_size
        with path.open("rb") as fh:
            if size > cap:
                fh.seek(-cap, os.SEEK_END)
            raw = fh.read(cap)
    except OSError:
        return "", False
    return raw.decode("utf-8", errors="replace"), size > cap


def _finished(proc: subprocess.Popen, *, keep_pid: bool) -> bool:
    if not keep_pid:
        return proc.poll() is not None
    # Never reap the leader before the last signal to its numeric group ID.
    if hasattr(os, "waitid"):
        return os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None
    # macOS Python 3.11 exposes process exit through kqueue, not waitid.
    event = select.kevent(proc.pid, filter=select.KQ_FILTER_PROC,
                          flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT, fflags=select.KQ_NOTE_EXIT)
    with contextlib.closing(select.kqueue()) as queue:
        try:
            return bool(queue.control([event], 1, 0))
        except ProcessLookupError:
            return True  # cannot attach to this already-exited, unreaped child


def _stop_posix_group(proc: subprocess.Popen, *, gentle: bool) -> None:
    if proc.returncode is not None:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(proc.pid, signal.SIGTERM)
    if gentle:
        deadline = time.monotonic() + .5
        while not _finished(proc, keep_pid=True) and time.monotonic() < deadline:
            time.sleep(.02)
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(proc.pid, signal.SIGKILL)


def run_process(
    argv: list[str], *, cwd: Path, env: dict[str, str], log_path: Path | None,
    timeout: int | float | None = None,
    cancel_event: threading.Event | None = None,
    tail_bytes: int = DEFAULT_TAIL_BYTES,
    scope_slot: tuple[str, Callable[[str], None]] | None = None,
    streams: tuple | None = None,
) -> ProcessResult:
    """Run one argv; without a log path, leave the caller's output streams attached."""
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
    stdout, stderr = streams or ((subprocess.PIPE, subprocess.STDOUT) if log_path else (None, None))
    started = time.monotonic()
    proc: subprocess.Popen | None = None
    job: WindowsJob | None = None
    reader: threading.Thread | None = None
    stop_reader = threading.Event()
    capture = _BoundedCapture(tail_bytes)
    timed_out = cancelled = False
    scope = primary = None
    ticket = scope_slot[0] if scope_slot else None
    try:
        if os.name == "nt" or scope_slot is not None:
            launcher = [sys.executable, str(Path(__file__).with_name("suite_process_child.py")), "--", *argv]
            proc = subprocess.Popen(  # nosec B603 - fixed launcher + validated argv
                scope_argv(ticket, launcher) if ticket else launcher, cwd=cwd,
                env=manager_env(env) if ticket else env, shell=False,
                stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                start_new_session=os.name != "nt",
            )
            try:
                if os.name == "nt":
                    job = WindowsJob()
                    job.assign(proc)
                elif ticket and scope_slot:
                    deadline = time.monotonic() + 10
                    while scope is None and proc.poll() is None and time.monotonic() < deadline:
                        scope = scope_for_process(proc.pid, ticket)
                        if scope is None:
                            time.sleep(.01)
                    if scope is None:
                        raise OSError("could not start the private Linux test scope")
                    scope_slot[1](scope)
                assert proc.stdin is not None
                proc.stdin.write(b"1")
                proc.stdin.close()
            except BaseException:
                with contextlib.suppress(OSError):
                    proc.kill()
                with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                    proc.wait(timeout=5)
                raise  # the outer finally closes any assigned Windows Job
        else:
            proc = subprocess.Popen(  # nosec B603 - validated argv, no shell
                argv, cwd=cwd, env=env, shell=False, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, start_new_session=True,
            )
        if proc.stdout is not None:
            reader = threading.Thread(
                target=_capture_output, args=(proc.stdout, capture, stop_reader),
                name=f"f0-output-{proc.pid}", daemon=True)
            reader.start()

        deadline = None if timeout is None else started + max(0, float(timeout))
        while not _finished(proc, keep_pid=os.name != "nt" and scope_slot is None):
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            if deadline is not None and time.monotonic() >= deadline:
                timed_out = True
                break
            time.sleep(_POLL_SECONDS)

        if scope and ticket:
            deadline = time.monotonic() + 10
            while not empty_after_stop(scope, ticket):
                if time.monotonic() >= deadline:
                    raise OSError("owned Linux test scope did not drain")
                time.sleep(.05)
        elif timed_out or cancelled:
            if job:
                job.terminate()
            else:
                _stop_posix_group(proc, gentle=True)
        elif job is None:
            _stop_posix_group(proc, gentle=False)  # also stop orphaned workers on normal exit
        proc.wait(timeout=5)
    except BaseException as error:
        primary = error
        if proc is not None and proc.returncode is None:
            try:
                if job:
                    job.terminate()
                elif scope_slot is None:
                    _stop_posix_group(proc, gentle=False)
                elif scope and ticket:
                    empty_after_stop(scope, ticket)  # the lease retains a populated scope
            except (OSError, RuntimeError) as exc:
                primary.add_note(f"F0 process cleanup: {exc}")
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                proc.wait(timeout=5)
        raise
    finally:
        if job:  # KILL_ON_JOB_CLOSE also catches orphaned descendants.
            job.close()
        incomplete_output = False
        if reader:
            reader.join(timeout=5)
            if reader.is_alive():
                incomplete_output = True
                stop_reader.set()
                reader.join(timeout=.2)
        elif proc is not None and proc.stdout is not None:
            with contextlib.suppress(OSError):
                proc.stdout.close()
        raw, truncated = capture.snapshot()
        truncated = truncated or incomplete_output
        if log_path is not None:
            try:
                log_path.write_bytes(raw)
            except OSError as exc:
                if primary is None:
                    raise
                primary.add_note(f"F0 attempt log: {exc}")
    tail = raw.decode("utf-8", errors="replace")
    rc = (RC_CANCELLED if cancelled else RC_TIMEOUT if timed_out
          else int(proc.returncode if proc and proc.returncode is not None else 126))
    return ProcessResult(rc, tail, time.monotonic() - started, truncated,
                         timed_out=timed_out, cancelled=cancelled)
