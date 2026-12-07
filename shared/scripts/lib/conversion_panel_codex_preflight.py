"""Shows, before anything is sent, that the Codex program gets no tool and adds nothing of its own (the panel's GPT voice, campaign dfp-binding).

The dossier is untrusted text, and ``codex exec`` is an agent. Feature switches alone leave it code execution, MCP resource tools and sub-agents,
because the tool set comes from the model catalog. So the call runs with a catalog entry cut down to text, and :func:`prepare` proves the result for the
installed version: ``codex debug prompt-input`` renders, locally and without a model call, the tools and messages of such a run, built from the
same :func:`settings` the call uses, once with an empty home and once with the home of the call. Any tool besides the inert question tool, or any message besides the two expected ones, refuses. The one thing no
switch removes is the global ``AGENTS.md`` of the Codex home, which would travel with every question: a home that has one is refused, and
``SHIPWRIGHT_PANEL_CODEX_HOME`` names another, logged-in home. Nothing here reads a credential.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import tempfile
from pathlib import Path

from lib import external_review_default_legs as legs
from lib.codex_review_prompt import scrubbed_env

__all__ = ["ALLOWED_TOOLS", "BASE_INSTRUCTIONS", "HOME_VAR", "child_env", "codex_home", "global_instructions", "prepare", "restricted_catalog", "run_tree", "settings",
           "surface_problem", "version_of"]

HOME_VAR = "SHIPWRIGHT_PANEL_CODEX_HOME"
BASE_INSTRUCTIONS = "Answer the request in exactly the form it asks for. Use no tools."
#: answered by Codex itself with "unavailable in Default mode": it reads nothing and reaches nobody
ALLOWED_TOOLS = frozenset({"functions.request_user_input"})
_PROBE = "panel preflight probe"
_INSTRUCTION_FILES = ("AGENTS.override.md", "AGENTS.md")
_DISABLED = ("shell_tool", "unified_exec", "view_image", "apps", "plugins", "browser_use", "browser_use_external", "computer_use", "image_generation",
             "multi_agent", "multi_agent_v2", "in_app_browser", "sleep_tool", "tool_suggest", "hooks", "memories", "goals", "skill_search", "remote_plugin",
             "code_mode", "code_mode_host", "standalone_web_search")
_CONFIG = ("sandbox_mode=read-only", "approval_policy=never", "model_reasoning_effort=medium", "web_search=disabled", "agents.enabled=false", "skills.include_instructions=false", "project_doc_max_bytes=0", "include_environment_context=false",
           "include_permissions_instructions=false", "include_apps_instructions=false", "include_collaboration_mode_instructions=false")
#: the catalog fields that decide the tool set; a catalog without them is a format this code does not know
_CATALOG_CUT = {"shell_type": "disabled", "apply_patch_tool_type": None, "experimental_supported_tools": [], "supports_search_tool": False,
                "tool_mode": "direct", "multi_agent_version": None, "node_repl_disabled": True, "input_modalities": ["text"],
                "base_instructions": BASE_INSTRUCTIONS, "model_messages": None}
_MUST_EXIST = ("slug", "shell_type", "experimental_supported_tools", "base_instructions")
_TIMEOUT = 60


def run_tree(argv: list[str], *, input: str, timeout: float, env: dict, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """The one launcher of every Codex call: ``subprocess.run`` that kills the whole tree on a timeout: on Windows ``codex`` is a ``.cmd`` shim whose child would keep the pipes open."""
    group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **group)
    try:
        out, err = proc.communicate(input.encode("utf-8"), timeout=timeout)
    except BaseException:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        try:
            proc.communicate(timeout=30)   # bounded: a kill that failed must not hang the run
        except subprocess.TimeoutExpired:
            pass
        raise
    return subprocess.CompletedProcess(argv, proc.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace"))


def settings(catalog: Path) -> list[str]:
    """The ``--disable`` and ``-c`` arguments of the check AND of the call: one list, so the check cannot prove another configuration than the one that runs."""
    out = [a for name in _DISABLED for a in ("--disable", name)]
    return out + [a for item in (*_CONFIG, f"model_catalog_json={Path(catalog).as_posix()}") for a in ("-c", item)]


def codex_home(environ=None) -> Path:
    env = os.environ if environ is None else environ
    return Path(env.get(HOME_VAR) or env.get("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()   # the call runs in another directory


def child_env(home: Path) -> dict[str, str]:
    """The review transport's allowlisted environment (no key, no token), with the Codex home set explicitly."""
    return {**scrubbed_env(), "CODEX_HOME": str(home)}


def global_instructions(home: Path) -> str:
    """The name of a non-empty global instruction file of ``home`` (``""`` = none). Unreadable counts as present."""
    for name in _INSTRUCTION_FILES:
        path = Path(home) / name
        try:
            if path.exists() and path.read_bytes().strip():
                return name
        except OSError:
            return name
    return ""


def _json_from(text: str, opener: str):
    return json.JSONDecoder().raw_decode(text[text.index(opener):])[0]


def restricted_catalog(models_output: str, model: str) -> dict | None:
    """A catalog holding only ``model``, cut down to text; ``None`` when the output has no such entry in the known shape."""
    try:
        entries = _json_from(models_output, "{")["models"]
        entry = next(m for m in entries if m.get("slug") == model)
    except (ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return None
    return {"models": [{**entry, **_CATALOG_CUT}]} if all(k in entry for k in _MUST_EXIST) else None


def surface_problem(rendered: str) -> str:
    """``""`` when the rendered run offers nothing but the inert tool and holds only our instructions and the probe, else why not."""
    try:
        items = _json_from(rendered, "[")
        offered, messages = set(), []
        for item in items:
            if item["type"] == "additional_tools":
                offered |= {f"{ns.get('name')}.{t.get('name')}" for ns in item["tools"] for t in ns.get("tools", [ns])}
            elif item["type"] == "message":
                messages.append((item["role"], "".join(c["text"] for c in item["content"])))
            else:
                return f"this Codex version adds an input of type {str(item['type'])[:40]!r}"
    except (ValueError, KeyError, TypeError, AttributeError):
        return "the output of `codex debug prompt-input` cannot be read"
    if offered - ALLOWED_TOOLS:
        return "this Codex version still offers tools: " + ", ".join(sorted(offered - ALLOWED_TOOLS))[:300]
    if sorted(messages) != sorted([("developer", BASE_INSTRUCTIONS), ("user", _PROBE)]):
        return f"this Codex version adds context of its own ({len(messages)} messages where 2 are expected, or another text)"
    return ""


def _run(run, argv: list[str], **kw) -> str:
    done = run(argv, input="", timeout=_TIMEOUT, **kw)
    if done.returncode != 0:
        raise OSError(f"codex {argv[1]} exited {done.returncode}")
    return done.stdout


def version_of(binary: str, env: dict, run=run_tree) -> str:
    try:
        return _run(run, [binary, "--version"], env=env).strip()[:80]
    except (OSError, subprocess.SubprocessError):
        return ""


def prepare(model: str, *, run=run_tree, environ=None) -> tuple[dict | None, str]:
    """``({"binary", "home", "catalog", "version"}, "")`` when the GPT voice may be asked, else ``(None, what to fix)``. Sends nothing."""
    binary = legs._resolve_codex_binary()
    if not binary:
        return None, "the Codex program is not installed (not found on PATH)"
    home = codex_home(environ)
    if not home.is_dir():
        return None, f"the Codex home does not exist; log in with CODEX_HOME set to it, or fix {HOME_VAR}"
    if name := global_instructions(home):
        return None, (f"the Codex home holds {name}, which Codex would send along with every question. Log in once into a separate empty home "
                      f"(set CODEX_HOME to it and run `codex login`) and name it in {HOME_VAR}")
    available, why = legs.is_codex_available(env=child_env(home))
    if not available:
        return None, why
    version = version_of(binary, child_env(home), run)
    if not version:
        return None, "the version of the Codex program cannot be read"
    try:
        with tempfile.TemporaryDirectory(prefix="shipwright-panel-check-", ignore_cleanup_errors=True) as tmp:
            empty, work, cat_path = Path(tmp) / "home", Path(tmp) / "work", Path(tmp) / "catalog.json"
            empty.mkdir()
            work.mkdir()
            env = child_env(empty)   # an empty home: what --ignore-user-config gives the call, and nothing of the operator's
            catalog = restricted_catalog(_run(run, [binary, "debug", "models"], env=env, cwd=work), model)
            if catalog is None:
                return None, f"{version}: the model list holds no readable entry for {model}"
            cat_path.write_text(json.dumps(catalog), encoding="utf-8")
            check = [binary, "debug", "prompt-input", "-c", f"model={model}", *settings(cat_path), _PROBE]
            # twice: as the call reads it (an empty home stands for --ignore-user-config), and in the home the call really uses
            problem = surface_problem(_run(run, check, env=env, cwd=work))
            if not problem and (own := surface_problem(_run(run, check, env=child_env(home), cwd=work))):
                problem = f"{own} in the Codex home of the call (for example through its config.toml; use a separate, empty home)"
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"{version}: the local check of the Codex program failed ({type(exc).__name__}: {str(exc)[:120]})"
    if problem:
        return None, f"{version}: {problem}. The panel's lock-down has to be adapted before GPT can be asked"
    return {"binary": binary, "home": home, "catalog": catalog, "version": version}, ""
