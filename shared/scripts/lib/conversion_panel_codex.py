"""One question to GPT through ``codex exec``, locked down (the panel's GPT voice, campaign dfp-binding, unit Tq).

Each call runs in a fresh empty directory with the prompt on stdin, an ephemeral read-only session that ignores the operator's config and rules,
every tool feature off, web search and sub-agents off, the cut-down model catalog of ``conversion_panel_codex_preflight`` and its allowlisted
environment. ``--strict-config`` makes a renamed setting stop the program instead of being ignored. The event stream decides whether the answer is
taken (``conversion_panel_codex_events``). One call, no retry: a voice is asked once.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from lib import conversion_panel_codex_preflight as pre
from lib.conversion_panel_codex_events import parse_events

__all__ = ["argv_for", "ask", "changed"]

_TIMEOUT = 300
_NO_TOOLS = "Do not call any tool, open anything or start any agent. Answer from the text below alone."


def argv_for(binary: str, model: str, work: Path, catalog: Path) -> list[str]:
    return [binary, "exec", "-m", model, "--json", "--strict-config", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral",
            "--ignore-user-config", "--ignore-rules", "--cd", str(work), *pre.settings(catalog)]


def changed(ready: dict) -> str:
    """Why the program or its home is no longer what the preflight checked (``""`` = unchanged)."""
    if name := pre.global_instructions(ready["home"]):   # it may have appeared since the preflight
        return f"the Codex home now holds {name}"
    if ready.get("version") and pre.version_of(ready["binary"], pre.child_env(ready["home"])) != ready["version"]:
        return "the Codex program changed since it was checked, or does not answer"
    return ""


def ask(ready: dict, system: str, user: str, *, model: str, run=pre.run_tree, timeout: float = _TIMEOUT) -> dict:
    """``{"status", "feedback", "route": "codex", "model", "cause", "reason", "events"}``; ``ready`` is what the preflight returned."""
    def failed(status: str, cause: str, reason: str, events: str = "") -> dict:
        return {"status": status, "feedback": "", "route": "codex", "model": model, "cause": cause, "reason": reason, "events": events}

    env = pre.child_env(ready["home"])
    if problem := changed(ready):
        return failed("skipped", "refused", problem)
    try:
        with tempfile.TemporaryDirectory(prefix="shipwright-panel-codex-", ignore_cleanup_errors=True) as tmp:
            work, catalog = Path(tmp) / "empty", Path(tmp) / "catalog.json"
            work.mkdir()
            catalog.write_text(json.dumps(ready["catalog"]), encoding="utf-8")
            done = run(argv_for(ready["binary"], model, work, catalog), input=f"{system}\n\n{_NO_TOOLS}\n\n{user}", timeout=timeout, env=env, cwd=work)
    except subprocess.TimeoutExpired:
        return failed("error", "error", f"codex exec timed out after {timeout}s")
    except OSError as exc:
        return failed("error", "error", f"codex exec could not run ({type(exc).__name__})")
    answer, cause, why = parse_events(done.stdout)
    if cause == "tool_use":   # first: a violation is named as one even when the program also failed
        return failed("violation", cause, why, done.stdout)
    if done.returncode != 0:
        line = next((ln for ln in reversed((done.stderr or "").splitlines()) if ln.strip()), "")
        return failed("error", "error", f"codex exec exited {done.returncode}: {line[:300]}", done.stdout)
    if cause:
        return failed("error", cause, why, done.stdout)
    return {"status": "success", "feedback": answer, "route": "codex", "model": model, "cause": "", "reason": "", "events": done.stdout}
