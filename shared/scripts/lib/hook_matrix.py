"""Find and run every registered Claude Code / Codex hook (root-files campaign R1e-1, BRIEF 14.6).

``enumerate_hooks`` reads every ``plugins/*/hooks/hooks.json`` and ``plugins/*/hooks-codex/hooks.json``
(the ``hooks`` wrapper unwrapped, every event, no filter: a caller that only knows some events filters
afterwards). An entry it cannot parse raises :class:`HookManifestError`, never a silent skip, because a
matrix that quietly lost hooks would read as clean.

``distinct`` collapses entries that would run the same code: same event, same first tool of the matcher,
same command text and the same bytes in every file the command names once the plugin's root is filled in.
The plugins register the same shared scripts, so 112 entries (Claude and Codex) become about 35 and,
expanded by ``per_tool``, about 70. The representative is the
first plugin in ``PLUGIN_TO_PHASE`` order, so a phase-aware hook (the phase-quality audit maps the plugin
root to a phase) never lands on a plugin it ignores.

``run_hook`` runs one command with event-shaped stdin in a project directory, GitHub logged out (a hook
that calls ``gh`` fails fast instead of waiting on the network) and the whole process tree killed on a
timeout, so no grandchild keeps writing to the fixture after the run.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import signal
import subprocess
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

#: Seconds one hook command may run (the SessionStart chain needs about 25 s logged out, under load more).
TIMEOUT_SECONDS = 120
#: Seconds to drain the pipes after the tree was killed (a survivor holding a pipe must not hang the run).
DRAIN_SECONDS = 10
#: Manifests, relative to a plugin directory, and the runtime each one feeds.
MANIFESTS = (("hooks/hooks.json", "claude"), ("hooks-codex/hooks.json", "codex"))
#: The phase order of ``lib/phase_quality/_constants.PLUGIN_TO_PHASE`` (kept literal: this module must not
#: import a phase package into a hook-less test process). A drift test pins the two together.
PHASE_ORDER = ("shipwright-project", "shipwright-design", "shipwright-plan", "shipwright-build",
               "shipwright-test", "shipwright-security", "shipwright-deploy", "shipwright-changelog",
               "shipwright-compliance", "shipwright-iterate", "shipwright-adopt")
_GH_TOKENS = ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN")
#: Prefixes of caller variables a hook must not inherit: ``GIT_*`` points git at another repository
#: (inside a git hook), ``SHIPWRIGHT_*`` / ``CLAUDE_*`` carry the caller's project root, run and session.
#: Claude Code sets none of the project ones, so the hook resolves its project from its cwd, as in R3.
_STRIP_PREFIXES = ("GIT_", "SHIPWRIGHT_", "CLAUDE_")
#: The second edit target of a write-tool case: a moved config at its new place (a guard on config edits).
CONFIG_TARGET = ".shipwright/config/shipwright_test_config.json"
#: Test switch that makes a hook read the flipped layout under pytest (``shipwright_paths.TEST_FLIPPED_ENV``).
FLIPPED_ENV = "SHIPWRIGHT_TEST_FLIPPED"
_WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})


class HookManifestError(ValueError):
    """A hooks manifest that cannot be read as event -> [matcher group -> [hook]]."""


@dataclass(frozen=True)
class HookCase:
    plugin: str
    event: str
    matcher: str | None
    command: str
    runtime: str = "claude"
    target: str = "src/app.py"  # the file a write-tool input edits

    @property
    def tool(self) -> str | None:
        """The first tool the matcher names (``Write|Edit`` -> ``Write``); None for no matcher."""
        return self.matcher.split("|")[0].strip() or None if self.matcher else None

    def case_id(self) -> str:
        script = self.command.replace('"', "").split("/")[-1].split()[0]
        where = "" if self.target == "src/app.py" else "@config"
        return f"{self.plugin}::{self.event}::{self.tool or '*'}{where}::{script}"


def per_tool(cases: list[HookCase]) -> list[HookCase]:
    """One case per tool a matcher names (``Write|Bash`` runs both), plus a moved-config edit for each
    write tool: a hook that branches on the tool or on the edited path takes every branch it has."""
    out: list[HookCase] = []
    for case in cases:
        tools = [t.strip() for t in case.matcher.split("|")] if case.matcher else [None]
        for tool in tools:
            one = case if tool in (None, "*", "") else replace(case, matcher=tool)
            out.append(one)
            if one.tool in _WRITE_TOOLS and case.event in ("PreToolUse", "PostToolUse"):
                out.append(replace(one, target=CONFIG_TARGET))
    return out


def _groups(manifest: Path) -> dict:
    try:
        raw = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HookManifestError(f"{manifest}: {exc}") from exc
    inner = raw.get("hooks", raw) if isinstance(raw, dict) else None
    if not isinstance(inner, dict):
        raise HookManifestError(f"{manifest}: not an object of events")
    return inner


def enumerate_hooks(plugins_root: Path | str) -> list[HookCase]:
    """Every command hook of every plugin manifest under *plugins_root*, in a stable order."""
    cases: list[HookCase] = []
    for plugin_dir in sorted(p for p in Path(plugins_root).iterdir() if p.is_dir()):
        for rel, runtime in MANIFESTS:
            manifest = plugin_dir / rel
            if not manifest.is_file():
                continue
            for event, groups in _groups(manifest).items():
                if not isinstance(groups, list):
                    raise HookManifestError(f"{manifest}: event {event!r} is not a list of matcher groups")
                for group in groups:
                    hooks = group.get("hooks") if isinstance(group, dict) else None
                    if not isinstance(hooks, list):
                        raise HookManifestError(f"{manifest}: a {event!r} group has no hooks list")
                    matcher = group.get("matcher")
                    if matcher is not None and not isinstance(matcher, str):
                        raise HookManifestError(f"{manifest}: a {event!r} matcher is not a string: {matcher!r}")
                    for hook in hooks:
                        if not isinstance(hook, dict) or not isinstance(hook.get("type"), str):
                            raise HookManifestError(f"{manifest}: a {event!r} hook entry has no type: {hook!r}")
                        if hook["type"] != "command":
                            continue  # a prompt/agent hook runs no command of ours
                        cmd = hook.get("command")
                        if not isinstance(cmd, str) or not cmd.strip():
                            raise HookManifestError(f"{manifest}: a {event!r} command hook has no command")
                        cases.append(HookCase(plugin_dir.name, event, matcher, cmd, runtime))
    return cases


def argv_for(case: HookCase, plugins_root: Path | str) -> list[str]:
    """The command as argv, with ``${CLAUDE_PLUGIN_ROOT}`` filled in for *case*'s plugin."""
    root = (Path(plugins_root) / case.plugin).resolve().as_posix()
    return shlex.split(case.command.replace("${CLAUDE_PLUGIN_ROOT}", root), posix=True)


def _code_digest(case: HookCase, plugins_root: Path | str) -> str:
    """Content of every file the command names AND of its sibling modules (what it imports locally): the
    same script under two plugin roots is one case only while its whole directory is byte-identical."""
    digest = hashlib.sha256()
    for token in argv_for(case, plugins_root):
        p = Path(token)
        if p.suffix and p.is_file():
            for f in sorted(p.parent.glob("*" + p.suffix)):
                digest.update(f.name.encode() + hashlib.sha256(f.read_bytes()).digest())
    return digest.hexdigest()


def _rank(plugin: str) -> tuple[int, str]:
    return (PHASE_ORDER.index(plugin) if plugin in PHASE_ORDER else len(PHASE_ORDER), plugin)


def distinct(cases: list[HookCase], plugins_root: Path | str) -> list[HookCase]:
    """One case per (runtime, event, tool, edit target, command text, code bytes); see the module text."""
    chosen: dict[tuple, HookCase] = {}
    for case in sorted(cases, key=lambda c: _rank(c.plugin)):
        key = (case.runtime, case.event, case.tool, case.target, case.command, _code_digest(case, plugins_root))
        chosen.setdefault(key, case)
    return sorted(chosen.values(), key=lambda c: (c.event, c.command, _rank(c.plugin)))


def _tool_input(tool: str | None, root: Path, target: str) -> dict:
    if tool in ("Bash", "PowerShell"):
        return {"command": "echo ok"}
    if tool in ("Agent", "Task"):
        return {"subagent_type": "general-purpose", "description": "probe", "prompt": "probe"}
    if tool == "Skill":
        return {"skill": "probe"}
    return {"file_path": str(root / target), "content": "{}\n", "old_string": "{}", "new_string": "{}"}


def stdin_for(case: HookCase, root: Path, state=None) -> str:
    """Event-shaped hook input; tool events use the matcher's first tool (default ``Edit``)."""
    where = state.workdir(root) if state else root  # file tool inputs name the tree the session works in
    payload: dict = {"session_id": "hook-matrix", "transcript_path": str(root / "_transcript.jsonl"),
                     "cwd": str(where), "hook_event_name": case.event}
    if case.event in ("PreToolUse", "PostToolUse"):
        tool = case.tool if case.tool and case.tool != "*" else "Edit"
        payload.update(tool_name=tool, tool_input=_tool_input(tool, where, case.target))
        if case.event == "PostToolUse":
            payload["tool_response"] = {}
    elif case.event == "UserPromptSubmit":
        payload["prompt"] = (state.prompt if state and state.prompt else "hook matrix probe")
    elif case.event == "SubagentStop":
        agent = case.tool if case.tool and case.tool != "*" else "general-purpose"
        # Keep transcript_path for historical hooks in release comparisons.
        payload.update(agent_type=agent, subagent_type=agent, agent_id="hook-matrix-agent",
                       agent_transcript_path=payload["transcript_path"])
    return json.dumps(payload)


def hook_env(case: HookCase, plugins_root: Path | str, root: Path, gh_config_dir: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(_STRIP_PREFIXES) and k not in _GH_TOKENS}
    env.update(GH_CONFIG_DIR=str(gh_config_dir), SHIPWRIGHT_SESSION_ID="hook-matrix",
               SHIPWRIGHT_LOOP_ID="hook-matrix-loop", SHIPWRIGHT_LOOP_UNIT_ID="hook-matrix-unit",
               SHIPWRIGHT_PHASE_QUALITY="1", CLAUDE_PROJECT_DIR=str(root),
               CLAUDE_PLUGIN_ROOT=(Path(plugins_root) / case.plugin).resolve().as_posix())
    if os.environ.get(FLIPPED_ENV) == "1":  # R3-4: run the hook as a flipped plugin (stripped above with SHIPWRIGHT_*)
        env[FLIPPED_ENV] = "1"
    return env


@dataclass(frozen=True)
class HookRun:
    returncode: int | None  # None: timed out (the tree was killed)
    stdout: str
    stderr: str
    launch_error: str = ""


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def run_hook(case: HookCase, plugins_root: Path | str, root: Path, *, timeout: int = TIMEOUT_SECONDS, state=None) -> HookRun:
    """Run *case* in *root*; never raises for a hook failure (a launch failure is ``launch_error``)."""
    with tempfile.TemporaryDirectory(prefix="hook-matrix-gh-") as gh_dir:
        kwargs: dict = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" \
            else {"start_new_session": True}
        try:
            argv = argv_for(case, plugins_root)
        except ValueError as exc:  # unbalanced quotes: the command cannot be split, so it cannot run
            return HookRun(None, "", "", launch_error=f"command cannot be split: {exc}")
        try:
            proc = subprocess.Popen(argv, cwd=state.workdir(root) if state else root, stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    encoding="utf-8", errors="replace",
                                    env=hook_env(case, plugins_root, root, Path(gh_dir)), **kwargs)
        except OSError as exc:
            return HookRun(None, "", "", launch_error=f"{type(exc).__name__}: {exc}")
        try:
            out, err = proc.communicate(stdin_for(case, root, state), timeout=timeout)
            return HookRun(proc.returncode, out, err)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            try:
                out, err = proc.communicate(timeout=DRAIN_SECONDS)
            except subprocess.TimeoutExpired:  # a survivor still holds a pipe: stop reading, keep going
                proc.kill()
                out, err = "", "(pipes not drained: a process outlived the tree kill)"
            return HookRun(None, out or "", err or "")
