"""Linux attempt lifetime: a unique systemd scope, proven empty by cgroup v2."""

from __future__ import annotations

import os
import re
import subprocess  # nosec B404 - fixed commands for this user's own scopes
from pathlib import Path, PurePosixPath

from scripts.lib._host_resource_locking import HostLeaseError

_CGROUP = Path("/sys/fs/cgroup")
_SYSTEMD = Path("/run/systemd/system")


def unit_name(ticket: str) -> str:
    return f"shipwright-f0-{ticket}.scope"


def user_runtime() -> Path:
    return Path("/run/user") / str(os.getuid())


def capable() -> bool:
    # Do not choose separate CPU pools based on a shell's environment or PATH.
    return (_CGROUP / "cgroup.controllers").is_file() and _SYSTEMD.is_dir()


def manager_ready() -> bool:
    return capable() and (user_runtime() / "systemd" / "private").is_socket()


def manager_env(env: dict[str, str]) -> dict[str, str]:
    runtime = str(user_runtime())
    return {**env, "XDG_RUNTIME_DIR": runtime, "DBUS_SESSION_BUS_ADDRESS": f"unix:path={runtime}/bus"}


def scope_argv(ticket: str, argv: list[str]) -> list[str]:
    return ["systemd-run", "--user", "--quiet", "--scope", f"--unit={unit_name(ticket)}",
            "--property=TimeoutStopSec=5s", "--", *argv]


def valid_path(value: object, ticket: str) -> bool:
    if not isinstance(value, str):
        return False
    path = PurePosixPath(value)
    return (path.is_absolute() and path.as_posix() == value and ".." not in path.parts
            and path.name == unit_name(ticket) and value.startswith("/user.slice/"))


def scope_for_process(pid: int, ticket: str) -> str | None:
    """Read only the still-handshake-blocked launcher, never a historic process ID."""
    try:
        rows = Path(f"/proc/{pid}/cgroup").read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return None
    for row in rows:
        if row.startswith("0::") and valid_path(row[3:], ticket):
            try:
                state = (_CGROUP / row[3:].lstrip("/") / "cgroup.events").read_text(encoding="ascii")
            except FileNotFoundError:
                return None
            if "populated 1" in state.splitlines():
                return row[3:]
    return None


def cgroup_view() -> str:
    """Identify both the cgroup namespace and the filesystem seen by this runner."""
    try:
        boot = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
        ns = Path("/proc/self/ns/cgroup").stat()
        fs = _CGROUP.stat()
        return f"{boot}:{ns.st_dev}:{ns.st_ino}:{fs.st_dev}:{fs.st_ino}"
    except OSError as exc:
        raise HostLeaseError(f"cannot verify the Linux cgroup view: {exc}") from exc


def empty_after_stop(scope: str, ticket: str, *, view: str | None = None) -> bool:
    """An absent cgroup is drained: the kernel never removes a populated group."""
    if not valid_path(scope, ticket) or not re.fullmatch(r"[0-9a-f]{32}", ticket):
        raise HostLeaseError("invalid owned F0 scope")
    if view is not None:
        current = cgroup_view()
        boot = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
        previous_boot, current_boot = view.split(":", 1)[0], current.split(":", 1)[0]
        if previous_boot != current_boot and all(boot.fullmatch(value) for value in (previous_boot, current_boot)):
            return True  # the previous boot's process tree cannot survive a reboot
        if current != view:
            raise HostLeaseError("cannot prove a prior test scope drained from another cgroup view")
    name = unit_name(ticket)
    events = _CGROUP / scope.lstrip("/") / "cgroup.events"
    if _scope_empty(events, name):
        return True
    try:
        result = subprocess.run(["systemctl", "--user", "--no-block", "stop", name],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
                                env=manager_env(os.environ), timeout=2)  # nosec B603 B607 - validated unique scope
    except (OSError, subprocess.SubprocessError) as exc:
        if _scope_empty(events, name):
            return True
        raise HostLeaseError(f"cannot stop owned scope {name}: {exc}") from exc
    if _scope_empty(events, name):
        return True
    if result.returncode:
        raise HostLeaseError(f"systemd refused to stop {name} (exit {result.returncode}); "
                             "capacity is still reserved; inspect the user manager before retrying")
    return False


def _scope_empty(events: Path, name: str) -> bool:
    try:
        rows = events.read_text(encoding="ascii").splitlines()
    except FileNotFoundError:
        return True
    except (OSError, UnicodeError) as exc:
        raise HostLeaseError(f"cannot read owned scope {name}: {exc}") from exc
    if "populated 0" in rows:
        return True
    if "populated 1" in rows:
        return False
    raise HostLeaseError(f"unreadable population state for {name}")
