"""Set-up of the promise tests: a scratch world and one call of the command through the active driver.

The promise tests reach the plugin only through this module, so a conversion unit that adds another
driver changes ``active_driver`` and never a locked test (once the trace freeze is written, that edit
needs an approved delta, because this file is frozen). What a promise requires is written in the
``test_promise_*.py`` files, where the lock hashes it; the one thing judged here is that ``report`` and
``text`` refuse a run that did not exit 0.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import golden_trace as gt

from . import world
from .driver_replay import ReplayDriver

PUBLIC_URL = "https://github.com/example/app"
PRIVATE_URL = "https://github.com/example/secret"


def active_driver() -> Any:
    """The one place that says which driver the promise tests run through."""
    return ReplayDriver()


def records_commits() -> list[tuple[str, dict]]:
    """The history of a project that keeps its own records (event log and traceability matrix)."""
    return world._records("")


class Bench:
    """One scratch world; ``grade`` runs the command once and returns what it printed and sent."""

    def __init__(self, root: Path, origin_url: str = PUBLIC_URL + ".git") -> None:
        self.world = world.build(root, origin_url)
        self._runs = 0

    def path(self, name: str) -> Path:
        return self.world.targets[name]

    def grade(self, target: str, *flags: str, **params: Any) -> gt.StepResult:
        self._runs += 1
        return active_driver().run_step(
            "grade", self.world, label=f"run{self._runs}", target=target, flags=flags, **params)

    def report(self, target: str, *flags: str, **params: Any) -> dict:
        result = self.grade(target, "--format", "json", *flags, **params)
        assert result.exit_code == 0, result.output["stderr"]
        return result.output["report"]

    def text(self, target: str, form: str = "terminal") -> str:
        result = self.grade(target, "--format", form)
        assert result.exit_code == 0, result.output["stderr"]
        return result.output["stdout"]

    def add_repo(self, name: str, commits: list[tuple[str, dict]], origin_url: str | None = None) -> str:
        path = self.world.root / "targets" / f"{name}-project"
        self.world.targets[name] = world._repo(self.world.env, path, commits, origin_url)
        return name

    def fresh_clone(self, of: str, name: str) -> str:
        """A second clone of the same commit, in another place under the same folder name."""
        dest = self.world.root / "clones" / name / self.path(of).name
        dest.parent.mkdir(parents=True)
        world._git(self.world.env, dest.parent, "clone", "-q", str(self.path(of)), str(dest))
        self.world.targets[name] = dest
        return name

    def with_intent(self, of: str, name: str) -> str:
        """A copy of a repository that declares a product intent."""
        dest = self.world.root / "variants" / name / self.path(of).name
        shutil.copytree(self.path(of), dest)
        intent = dest / ".shipwright" / "planning" / "intent.md"
        intent.parent.mkdir(parents=True, exist_ok=True)
        intent.write_bytes(b"# Intent\n\nPurpose: sample.\n")
        self.world.targets[name] = dest
        return name
