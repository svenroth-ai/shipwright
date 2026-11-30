#!/usr/bin/env python3
"""F0 host-health probe: is starting a process slow on this host right now?

On 2026-11-29 a degraded Windows host took 0.7 s per `git --version` (healthy: about
0.02 s). Every test unit spawns hundreds of processes, so F0 ran into its unit timeout
and looked like a test problem; a reboot fixed it. This probe times a few cheap process
starts BEFORE the suite and warns loudly when the median is far above healthy, with the
measured numbers and the advice to reboot. It never fails F0 and never changes what runs:
a slow host is a reason to look, not a test result.

ASCII-only operator strings (a cp1252 console raises UnicodeEncodeError, #244).
"""

from __future__ import annotations

import statistics
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
import time
from dataclasses import dataclass
from typing import Callable

#: Median seconds per start above which the host counts as sick. Healthy measured
#: 2026-11-30 on the 24-core dev host: git 0.008 s, python 0.02 s idle, python up to
#: 0.3 s while six xdist workers run (interpreter start is load-sensitive, git barely);
#: sick 2026-11-29: git 0.7 s. So `git` carries the verdict at 0.25 s and `python` only
#: counts far above any loaded-but-healthy start.
SLOW_SECONDS = 0.25
PYTHON_SLOW_SECONDS = 1.0
SAMPLES = 5
#: `SHIPWRIGHT_F0_HOST_CHECK=0` skips the probe (it only ever warns).
ENV_OFF = "SHIPWRIGHT_F0_HOST_CHECK"


@dataclass(frozen=True)
class Probe:
    label: str
    median: float | None  # None: could not be measured
    error: str = ""


def _commands() -> tuple[tuple[str, list[str]], ...]:
    return (("git --version", ["git", "--version"]),
            ("python -c pass", [sys.executable, "-c", "pass"]))


def _limit(label: str) -> float:
    return PYTHON_SLOW_SECONDS if label.startswith("python") else SLOW_SECONDS


def measure(runner: Callable[..., object] = subprocess.run,
            clock: Callable[[], float] = time.perf_counter,
            samples: int = SAMPLES) -> list[Probe]:
    """Median start-to-exit time of each probe command. Never raises."""
    out = []
    for label, argv in _commands():
        times = []
        try:
            for _ in range(samples):
                started = clock()
                runner(argv, capture_output=True, shell=False, timeout=30)  # nosec B603
                times.append(clock() - started)
        except (OSError, subprocess.SubprocessError) as exc:
            out.append(Probe(label, None, f"{type(exc).__name__}: {exc}"))
            continue
        out.append(Probe(label, statistics.median(times)))
    return out


def is_sick(probes: list[Probe]) -> bool:
    return any(p.median is not None and p.median > _limit(p.label) for p in probes)


def render(probes: list[Probe]) -> list[str]:
    """One summary line; a loud block when the host is sick."""
    parts = [f"{p.label} {p.median:.3f}s (limit {_limit(p.label)}s)" if p.median is not None
             else f"{p.label} not measured ({p.error[:80]})" for p in probes]
    line = f"F0 host health: median process start {', '.join(parts)}"
    if not is_sick(probes):
        return [line + " - ok"]
    bar = "!" * 78
    return [bar, line + " - SLOW",
            "WARNING: starting a process on this host is far slower than healthy "
            "(about 0.02s).",
            "Every test spawns processes, so units may time out for no test reason. "
            "Consider a reboot",
            "before trusting a timeout or a red unit from this run (2026-11-29: 0.7s "
            "per git --version,", "F0 timed out, a reboot fixed it). F0 continues.", bar]


def check(say: Callable[[str], None], env: dict | None = None, **kwargs) -> list[Probe]:
    """Measure and print; returns the probes (empty when switched off)."""
    import os
    if (env if env is not None else os.environ).get(ENV_OFF) == "0":
        say(f"F0 host health: not measured ({ENV_OFF}=0)")
        return []
    probes = measure(**kwargs)
    for line in render(probes):
        say(line)
    return probes
