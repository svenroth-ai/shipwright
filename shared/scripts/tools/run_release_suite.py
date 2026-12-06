#!/usr/bin/env python3
"""The release suite: one deterministic test per key scenario, all run before a release (intent-pyramid U8c).

    run_release_suite.py [--project-root DIR] [--budget-minutes N] [--only SCN-xx]... [--json]

Every scenario of ``intent.md`` that has a bound test (``pytest.mark.scenario("SCN-xx")``, see ``select_scenarios.py``) is run in
full, one pytest process per test root (the repo allows one root per process), scenario after scenario in id order. A scenario
without a test stays listed with the reason ``shared/config/scenario_selection.json`` gives. ``release.py prepare`` runs this tool
and refuses to prepare a release while a scenario is red.

**The budget is a deadline, not a measurement.** The whole suite has ``release_suite.budget_minutes`` (config, 30). Every pytest
process gets only the time that is left; one still running at the deadline is killed and the scenario is ``timeout``, which is red
like a failure, named in the answer. A slow suite therefore never passes quietly and never hangs a release: the maintainer fixes the
slow scenario or, knowingly, releases with ``release.py prepare --skip-release-suite "<reason>"`` (recorded).

**Offline, as far as an environment can make it.** The tests run with a built environment: every variable that looks like a secret,
every ``SHIPWRIGHT_*`` / ``CLAUDE*`` variable and the ssh agent are dropped, ``gh`` and ``git`` get an empty config and ``gh`` a dead
host, ``uv`` is offline and HTTP traffic goes to a closed local port. A test that reaches for the network or the operator's login
fails. It is not a sandbox: a program that ignores all of these is not stopped.

Not applicable (exit 0) for a project without ``shared/config/scenario_selection.json`` (every project but Shipwright itself).

Exit codes: ``0`` passed or not applicable - ``1`` a scenario failed or timed out, or the bindings, the intent and the config
disagree - ``2`` bad usage or an unreadable config. ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
import tempfile
import time
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
for _p in (str(_SCRIPTS), str(_SCRIPTS.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from scripts.tools.scenario_index import bind  # noqa: E402
from scripts.tools.scenario_select import runs_for  # noqa: E402
from scripts.tools.select_scenarios import ConfigError, check, intent_scenarios, load_config, tracked_files  # noqa: E402

SUITE_VERSION = 1  # the answer shape release_suite_gate.py in the changelog plugin reads
CONFIG_REL = "shared/config/scenario_selection.json"
DEFAULT_BUDGET_MINUTES = 30.0
_SECRET = re.compile(r"(KEY|TOKEN|SECRET|PASSW|CREDENTIAL|(?:^|_)(?:PAT|PWD|AUTH)(?:_|$))", re.IGNORECASE)
_TAIL = 900
# a pytest summary that says a test did not run and still passed: the scenario was not run in full
_NOT_RUN = re.compile(r"\b\d+ (skipped|deselected|xfailed|xpassed)\b")
MAX_BUDGET_MINUTES = 1440.0  # a day: far beyond any sane suite, far below what a wait call can overflow on any platform
# the way CI and F0 start a test root (uv provides pytest); --offline: the suite never resolves a package over the network, a cold
# uv cache fails the scenario with uv's own message instead of downloading
UV_PYTEST = ("uv", "run", "--offline", "--with", "pytest", "--with", "pytest-mock", "pytest")


def offline_env(parent: dict[str, str]) -> dict[str, str]:
    """The environment the tests run in: the caller's, without anything secret-shaped, with ``gh`` pointed at a dead host."""
    env = {k: v for k, v in parent.items() if not _SECRET.search(k) and not k.startswith(("GIT_", "SHIPWRIGHT_", "CLAUDE"))
           and k not in ("SSH_AUTH_SOCK", "SSH_AGENT_PID")}
    dead = "http://127.0.0.1:9"
    env.update({"GH_HOST": "gh.invalid", "GH_PROMPT_DISABLED": "1", "GH_NO_UPDATE_NOTIFIER": "1", "GH_CONFIG_DIR": os.devnull,
                "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "UV_OFFLINE": "1",
                "HTTP_PROXY": dead, "HTTPS_PROXY": dead, "ALL_PROXY": dead, "http_proxy": dead, "https_proxy": dead, "all_proxy": dead,
                "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost", "PYTHONDONTWRITEBYTECODE": "1"})
    return env


def tree_state(root: Path) -> dict:
    """Which tree was tested: ``head`` (sha, or empty) and ``dirty`` (uncommitted changes exist; ``None`` when git cannot say)."""
    def git(*a: str) -> str | None:
        try:
            p = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, timeout=30, check=False)  # nosec B603 B607
        except (OSError, subprocess.SubprocessError):
            return None
        return p.stdout.strip() if p.returncode == 0 else None
    status = git("status", "--porcelain")
    return {"head": git("rev-parse", "HEAD") or "", "dirty": None if status is None else bool(status)}


def budget_of(config: Path) -> float:
    try:
        value = json.loads(config.read_text(encoding="utf-8")).get("release_suite", {}).get("budget_minutes", DEFAULT_BUDGET_MINUTES)
        value = float(value)
    except (OSError, ValueError, AttributeError, TypeError):
        return DEFAULT_BUDGET_MINUTES
    return value if math.isfinite(value) and 0 < value <= MAX_BUDGET_MINUTES else DEFAULT_BUDGET_MINUTES  # NaN, zero, negative or absurd would switch the deadline off


def _kill_tree(proc: subprocess.Popen) -> None:
    """Stop ``proc`` and everything it started (``uv`` starts pytest: killing only ``uv`` would leave pytest burning a core)."""
    if os.name == "nt":
        try:
            killed = subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False, timeout=30)  # nosec B603 B607
        except subprocess.SubprocessError:
            killed = None
        if killed is None or killed.returncode != 0:
            proc.kill()  # at least the direct child
    else:
        import signal
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()


def _run_limited(argv: list[str], cwd: Path, env: dict[str, str], timeout: float) -> subprocess.CompletedProcess:
    """``subprocess.run`` with a deadline that kills the whole process tree; ``TimeoutExpired`` after the kill.

    Output goes to temporary files, not pipes: a grandchild the kill missed keeps a file handle, which blocks nobody, where it would
    keep a pipe open and block the read for good (Windows ``communicate`` waits for every holder of the pipe)."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(argv, cwd=str(cwd), env=env, stdout=out, stderr=err, stdin=subprocess.DEVNULL,  # nosec B603
                                start_new_session=os.name != "nt")
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass  # the kill did not take: report the timeout anyway, never wait for it
            raise

        def text(handle) -> str:
            handle.seek(0)
            return handle.read().decode("utf-8", errors="replace")

        return subprocess.CompletedProcess(argv, proc.returncode, text(out), text(err))


def run_scenario(root: Path, scenario: str, runs: list[dict], deadline: float, env: dict[str, str],
                 pytest_cmd: tuple[str, ...] = UV_PYTEST) -> dict:
    """Run one scenario's pytest invocations; ``status`` is passed, failed or timeout, ``minutes`` the wall time."""
    started = time.monotonic()
    result: dict = {"scenario": scenario, "status": "passed", "failed_roots": [], "tail": ""}
    for run in runs:
        left = deadline - time.monotonic()
        if left <= 0:
            result.update(status="failed" if result["status"] == "failed" else ("timeout" if run is not runs[0] else "not_run"),  # a failure stays a failure, only the label
                          tail="the suite deadline was reached before this test root started")
            result["failed_roots"].append(run["root"])
            break
        try:
            proc = _run_limited([*pytest_cmd, *run["args"], "-q", "-rsxX", "-p", "no:cacheprovider", "-m", ""], root, env, left)  # -m "": the ini filters (not slow, not empirical) do not hide a bound test
        except OSError as exc:
            result.update(status="failed", tail=f"cannot start uv: {exc}")
            result["failed_roots"].append(run["root"])
            break
        except subprocess.TimeoutExpired:
            result.update(status="failed" if result["status"] == "failed" else "timeout",
                          tail=f"pytest {run['root']} was still running at the suite deadline and was stopped")
            result["failed_roots"].append(run["root"])
            break
        if proc.returncode != 0:
            result.update(status="failed", tail=(proc.stdout + proc.stderr)[-_TAIL:])
            result["failed_roots"].append(run["root"])
        elif (hit := _NOT_RUN.search(proc.stdout)):  # exit 0 with tests that did not run: a scenario that did not run in full is not green
            result.update(status="failed", tail=f"{hit.group(0)} in a scenario run (a scenario must run in full): " + proc.stdout[-_TAIL:])
            result["failed_roots"].append(run["root"])
    result["minutes"] = round((time.monotonic() - started) / 60, 2)
    return result


def run_suite(root: Path, config: Path, *, budget_minutes: float | None = None, only: tuple[str, ...] = (),
              env: dict[str, str] | None = None, pytest_cmd: tuple[str, ...] = UV_PYTEST) -> dict:
    """The suite's answer (the JSON the CLI prints). Never raises for a red scenario: that is the answer."""
    limits, unbound = load_config(config)
    files = tracked_files(root)
    bound, broken = bind(root, [f for f in files if f.endswith(".py")])
    scenarios = intent_scenarios(root)
    budget = float(budget_minutes if budget_minutes is not None else budget_of(config))
    if not (math.isfinite(budget) and 0 < budget <= MAX_BUDGET_MINUTES):
        raise ConfigError(f"the budget must be a positive number of minutes up to {MAX_BUDGET_MINUTES:g}, got {budget}")
    answer: dict = {"suite_version": SUITE_VERSION, "status": "passed", "budget_minutes": budget, "minutes": 0.0, "scenarios": [],
                    "failed": [], "unbound": {s: unbound[s] for s in scenarios if s in unbound}, "detail": "", **tree_state(root)}
    problems = check(bound, broken, scenarios, limits, unbound)
    if problems:
        answer.update(status="inconsistent", detail="the scenario bindings, the intent and the config disagree: " + "; ".join(problems[:5]))
        return answer
    chosen = sorted(s for s in bound if not only or s in only)
    if only and set(only) - set(chosen):
        raise ConfigError(f"--only names {sorted(set(only) - set(chosen))}, which has no bound test")
    if not chosen:
        answer.update(status="failed", detail="no scenario has a bound test: an empty release suite proves nothing")
        return answer
    started = time.monotonic()
    deadline = started + budget * 60
    for scn in chosen:
        row = run_scenario(root, scn, runs_for(bound[scn]), deadline, env if env is not None else offline_env(dict(os.environ)),
                           pytest_cmd)
        answer["scenarios"].append(row)
        if row["status"] != "passed":
            answer["failed"].append(scn)
    answer["minutes"] = round((time.monotonic() - started) / 60, 2)
    if answer["failed"]:
        names = ", ".join(f"{r['scenario']} ({r['status']})" for r in answer["scenarios"] if r["status"] != "passed")
        answer.update(status="failed", detail=f"release suite red: {names}")
    else:
        answer["detail"] = f"{len(chosen)} scenario(s) green in {answer['minutes']} min of {budget:g}" + (" (uncommitted changes were in the tree)" if answer["dirty"] else "")
    return answer


def _args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--budget-minutes", type=float, default=None)
    ap.add_argument("--only", action="append", default=[], help="run only this scenario (repeatable); for tests and bisecting")
    ap.add_argument("--json", action="store_true")
    return ap.parse_args()


def main() -> int:
    args = _args()
    root = Path(args.project_root).resolve()
    config = root / CONFIG_REL
    if not config.is_file():
        answer = {"suite_version": SUITE_VERSION, "status": "not_applicable", "scenarios": [], "failed": [], "minutes": 0.0,
                  "detail": f"no {CONFIG_REL} in this project: it has no key-scenario release suite"}
    else:
        try:
            answer = run_suite(root, config, budget_minutes=args.budget_minutes, only=tuple(args.only))
        except ConfigError as exc:
            print(f"run_release_suite: {exc}", file=sys.stderr)
            return 2
    print(json.dumps(answer, indent=2) if args.json else answer["detail"])
    return 1 if answer["status"] in ("failed", "inconsistent") else 0


if __name__ == "__main__":
    sys.exit(main())
