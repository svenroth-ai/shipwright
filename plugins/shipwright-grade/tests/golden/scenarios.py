"""The scenarios S1 to S5 of ``conversion_definition.json``, each a list of runs of the one command.

A run is the behaviour the conversion keeps: S5 enriches a private repository given as a web
address after the private flag alone, because typing a github.com address is the first consent
(finding F-03, operator decision at gate 1).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import golden_trace as gt

from . import GOLDEN_DIR, world
from .driver_replay import TRACE_FIELDS, ReplayDriver

_PUBLIC = "https://github.com/example/app"
_PRIVATE = "https://github.com/example/secret"
_OTHER_HOST = "https://code.example.invalid/acme/app"
_COMPANY_GITHUB = "https://github.example.invalid/acme/app"
_JSON = ("--format", "json")
_NET = ("--allow-network",)
_NET_PRIVATE = ("--allow-network", "--allow-network-private")


@dataclass(frozen=True)
class Scenario:
    id: str
    origin_url: str
    acs: tuple[str, ...]
    runs: tuple[dict[str, Any], ...]

    @property
    def trace_path(self) -> Path:
        return GOLDEN_DIR / f"{self.id}.trace.json"


def _run(label: str, target: str, *flags: str, **extra: Any) -> dict[str, Any]:
    """``exit`` is the code the run must end with: 0 a report, 2 a refused target."""
    return {"label": label, "target": target, "flags": flags, "exit": 0, **extra}


def _acs(*numbers: int) -> tuple[str, ...]:
    return tuple(f"FR-01.18/AC{n:02d}" for n in numbers)


def _remote(label: str, url: str, *flags: str, **extra: Any) -> dict[str, Any]:
    extra.setdefault("clones", (url,))
    return _run(label, extra.pop("target", url), *flags, **extra)


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("S1", _PUBLIC + ".git", _acs(1, 2, 3, 4, 5, 6, 7, 9), (
        _run("json", "sample", *_JSON, raw=True),
        _run("dot", ".", *_JSON),
        _run("terminal", "sample"),
        _run("markdown", "sample", "--format", "markdown"),
        _run("html", "sample", "--format", "html"),
        _run("json-again", "sample", *_JSON),
        _run("managed", "managed", *_JSON),
        _run("stale", "stale", *_JSON),
        _run("no-tests", "no-tests", *_JSON),
        _run("capped", "well-run", *_JSON),
        _run("empty", "empty", *_JSON),
        _run("intent-json", "intent", *_JSON),
        _run("intent-terminal", "intent"),
        _run("not-a-repo", "plain-dir", exit=2),
    )),
    Scenario("S2", _PUBLIC + ".git", _acs(1, 4, 7), (
        _run("network", "sample", *_JSON, *_NET, junit=True),
        _run("network-terminal", "sample", *_NET),
        _run("gh-absent", "sample", *_JSON, *_NET, gh="absent"),
    )),
    Scenario("S3", _PUBLIC + ".git", _acs(1), (
        _remote("url", _PUBLIC, *_JSON),
        # F-15: a name/name that is no folder is not fetched; the offered clone must stay unused.
        _remote("shorthand", _PUBLIC, *_JSON, target="example/app", exit=2),
        _remote("unreachable", _PUBLIC, *_JSON, clones=(), exit=2),
    )),
    Scenario("S4", _PUBLIC + ".git", _acs(1), (
        _remote("other-host", _OTHER_HOST, *_JSON),
        _remote("other-host-asked", _OTHER_HOST, *_JSON, *_NET),
        _remote("company-github", _COMPANY_GITHUB, *_JSON),
        _remote("company-github-asked", _COMPANY_GITHUB, *_JSON, *_NET),
        _remote("no-clone", _OTHER_HOST, "--no-clone", exit=2),
        _remote("http-scheme", "http://code.example.invalid/acme/app", clones=(), exit=2),
    )),
    Scenario("S5", _PRIVATE + ".git", _acs(1, 8), (
        _run("one-consent", "sample", *_JSON, *_NET, gh="private"),
        _run("two-consents", "sample", *_JSON, *_NET_PRIVATE, gh="private"),
        _run("private-flag-alone", "sample", *_JSON, "--allow-network-private", gh="private"),
        _run("no-flag", "sample", *_JSON, gh="private"),
        _remote("url-private", _PRIVATE, *_JSON, gh="private"),
        _remote("url-private-flag-alone", _PRIVATE, *_JSON, "--allow-network-private", gh="private"),
    )),
)}


@dataclass
class Outcome:
    results: dict[str, gt.StepResult]
    trace: dict[str, Any]
    env: dict[str, str]


def play(scenario: Scenario, root: Path, driver: Any = None) -> Outcome:
    """Run every run of ``scenario`` in a fresh world under ``root`` and collect its trace."""
    scratch = world.build(root, scenario.origin_url)
    plan = [("grade", params) for params in scenario.runs]
    results = gt.run_scenario(driver or ReplayDriver(), scratch, plan)
    trace = gt.collect(scratch, results, whitelist=TRACE_FIELDS)
    return Outcome({r.output["label"]: r for r in results}, trace, scratch.env)
