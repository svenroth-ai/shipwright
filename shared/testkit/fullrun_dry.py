"""Full-run harness, ``dry`` command: the replay driver as a stand-in model, over a built run (replay only, no model).

Ported from the external harness (``cmd_dry``) onto the generic loader: ``load`` reads the plugin's conversion definition
from ``run.json``, so the golden package comes from the definition, not from names in this file. It runs the golden
root's ``release_flow`` over the built scratch under the environment ``env.sh`` gives a model run, and writes
``dry_steps.json`` and ``dry_commands.json``; ``collect`` then compares the dry trace with the committed replay trace.
Two differences from the original: only a run built at a ``release_flow`` is replayed (a run captured at a step, even the first, is
refused: the original replayed a whole flow it had not been built for), and the shell that sources ``env.sh`` starts from the
scratch's allowlisted environment, not the caller's. It also refuses what a replay cannot reproduce (a fault hook, a dispatched run
that waits for a person, a flow setting it does not know) and a folder that was used before (``dry.started`` marks a replay that died
half-way). Standard library + the repo testkit.
"""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

from fullrun_build import jsonable
from fullrun_env import shell_quote
from fullrun_tree import load


PREPARE_KEYS = ("phase_task_id", "version", "from_version")
FLOW_KEYS = ("release_page", "pipeline", "close", "skip")
STARTED = "dry.started"  # written before the replay touches the scratch: a replay that dies half-way still marks the run as used


def _refuse_what_it_cannot_replay(run: dict, out: Path) -> None:
    """A fault scenario differs from its trace by design, and the replay of a run that waits for a person is not one pass."""
    name = run.get("scenario")
    if run.get("kind") != "release_flow":
        raise SystemExit(f"dry replays a whole release flow; {name} was built as {run.get('kind')!r} (step {run.get('capture_step')!r})")
    if run.get("before_hooks"):
        raise SystemExit(f"{name} injects a fault before {', '.join(run['before_hooks'])}: its hook lives in the golden test, "
                         "so dry would differ from the trace by design")
    if run.get("dispatch"):
        raise SystemExit(f"{name} is a dispatched run that waits for a person's merge and resumes in a second pass: dry replays one pass")
    if not isinstance(run.get("flow"), dict) or not (run["flow"].get("autonomy") or run.get("autonomy")):
        raise SystemExit(f"{name}: run.json has no flow or autonomy setting to replay")
    unknown = sorted(set(run["flow"]) - {"autonomy", *PREPARE_KEYS, *FLOW_KEYS})
    if unknown:
        raise SystemExit(f"{name}: dry does not know the flow setting(s) {', '.join(unknown)}")
    used = [n for n in (STARTED, "dry_steps.json", "final.txt", "transcript.jsonl") if (out / n).exists()]
    if used:  # the replay changes the scratch for good: one replay, and never over a run a model has worked on
        raise SystemExit(f"{out} already holds {', '.join(used)}: dry needs a build of its own, used once")


def _without_ghbin(path: str, ghbin: Path) -> str:
    def other(entry: str) -> bool:
        try:
            return Path(entry).resolve() != ghbin.resolve()
        except OSError:
            return True
    return os.pathsep.join(p for p in path.split(os.pathsep) if other(p))


def cmd_dry(a) -> None:
    out = Path(a.out).resolve()
    run, s, golden, mods = load(out)
    _refuse_what_it_cannot_replay(run, out)
    core = importlib.import_module("golden.scenario_core")
    dr = importlib.import_module("golden.driver_replay")
    bash = dr.find_bash()
    if not bash:  # before the marker: nothing has touched the scratch yet
        raise SystemExit("dry needs bash (Git Bash on Windows): the env file is a shell file")
    (out / STARTED).write_text("the dry replay started\n", encoding="utf-8")
    scratch_env = dict(s.env)  # bash starts from the scratch's own allowlisted environment, never the caller's (no secrets, no GIT_DIR)
    # the env every command runs under is what `source <out>/env.sh` gives bash (as the subagent's commands get it)
    dump = subprocess.run([bash, "-c", f"source {shell_quote((out / 'env.sh').as_posix())} && "
                           f"{shell_quote(Path(sys.executable).as_posix())} -c 'import os,json;print(json.dumps(dict(os.environ)))'"],
                          capture_output=True, text=True, encoding="utf-8", env=scratch_env)
    if dump.returncode != 0:
        raise SystemExit(f"sourcing {out / 'env.sh'} failed: {dump.stderr.strip()[-300:]}")
    s.env.clear()
    s.env.update(json.loads(dump.stdout))
    # A bare gh on a model run's PATH is the logged-in shim (a model may call it); the replay driver reaches gh through the seam
    # prefix only, and a bare gh a POSIX script finds on PATH would add calls the replay never makes. Drop that folder.
    s.env["PATH"] = _without_ghbin(s.env["PATH"], out / "ghbin")
    driver = dr.ReplayDriver()
    flow = dict(run["flow"])
    autonomy = flow.pop("autonomy", None) or run["autonomy"]
    prep = {k: v for k, v in flow.items() if k in PREPARE_KEYS}
    kw = {k: v for k, v in flow.items() if k in FLOW_KEYS}
    results = core.release_flow(driver, s, autonomy, **kw, **prep)
    (out / "dry_steps.json").write_text(json.dumps([{"step": r.step, "exit_code": r.exit_code, "output": jsonable(r.output)}
                                                    for r in results], indent=2), encoding="utf-8")
    (out / "dry_commands.json").write_text(json.dumps([{"key": c["key"], "exit": c["exit"]} for c in driver.log], indent=2),
                                           encoding="utf-8")
    print("dry steps:", [(r.step, r.exit_code) for r in results])
