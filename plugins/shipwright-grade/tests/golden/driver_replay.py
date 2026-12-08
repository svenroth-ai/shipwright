"""The replay driver: today's prose of ``skills/grade/SKILL.md``, one step per prescribed command.

The prose prescribes one command (SKILL.md "Usage", pinned copy line 138): ``uv run --project
"${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/tools/grade.py" <path-or-url> [--format ...]
[--allow-network] [--allow-network-private] [--no-clone]``, run from wherever the user's session is.
The step ``grade`` runs exactly that argument list through ``launcher.py`` (which supplies the two
test seams), with the scenario's repository as the session directory and with no input.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from typing import Any

import golden_trace as gt

from . import GOLDEN_DIR
from .world import World, tree_digest

_LAUNCHER = GOLDEN_DIR / "launcher.py"
# The HTML footer's wall-clock stamp: the only part of a report that may differ between two runs.
_GENERATED_AT = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC")
TRACE_FIELDS = ("label", "cwd", "argv", "report", "stdout", "stderr", "targets_unchanged", "scratch_purged")


class ReplayDriver:
    name = "replay"
    steps = frozenset({"grade"})

    def run_step(self, step: str, scratch: World, **params: Any) -> gt.StepResult:
        label, target = params["label"], params["target"]
        flags = list(params.get("flags", ()))
        argv = [str(scratch.targets.get(target, target)), *flags]
        spec = scratch.root / "spec.json"
        spec.write_text(json.dumps({
            "log": str(scratch.log), "gh": params.get("gh", "public"),
            "junit": params.get("junit", False),
            "clones": {url: str(scratch.origin) for url in params.get("clones", ())},
        }), encoding="utf-8")
        session_dir = str(scratch.targets[params.get("cwd", "sample")])
        graded = session_dir if target == "." else str(scratch.targets.get(target, scratch.repo))
        head = subprocess.run(["git", "-C", graded, "rev-parse", "-q", "--verify", "HEAD"], env=scratch.env,
                              capture_output=True, text=True, timeout=60).stdout.strip()
        before_calls = len(scratch.gh_argv_log())
        before = tree_digest(scratch.root)
        done = subprocess.run(
            [sys.executable, str(_LAUNCHER), str(spec), *argv], cwd=session_dir,
            env=scratch.env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=180)
        output: dict[str, Any] = {
            "label": label, "cwd": session_dir, "argv": argv, "stderr": done.stderr.strip(),
            "targets_unchanged": tree_digest(scratch.root) == before,
            "scratch_purged": not list((scratch.root / "tmp").iterdir()),
            "calls": scratch.gh_argv_log()[before_calls:], "head": head,
        }
        if done.returncode == 0 and "json" in flags:
            output["report"] = json.loads(done.stdout)
        if "report" not in output or params.get("raw"):  # raw: one JSON run also keeps its byte form
            output["stdout"] = _GENERATED_AT.sub("<generated-at>", done.stdout)
        return gt.StepResult(step, done.returncode, output)
