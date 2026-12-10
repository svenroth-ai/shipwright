"""Which Codex home the external-review Codex calls run in, and whether it may be used.

``codex exec`` sends the global ``AGENTS.md`` of its Codex home with every question, i.e. the operator's private
instructions would reach an outside LLM. The conversion panel therefore runs in a separate, logged-in, EMPTY home and
refuses one that holds an instruction file; the Codex review leg uses the same rule through this module (no second
implementation). Nothing here reads a credential.

Resolution order: ``SHIPWRIGHT_PANEL_CODEX_HOME``, else ``CODEX_HOME``, else ``~/.codex-panel`` when that directory
exists, else ``~/.codex`` (unchanged behaviour for operators without a private ``AGENTS.md``).
"""

from __future__ import annotations

import os
from pathlib import Path

try:  # bare: this directory is on sys.path
    from codex_review_prompt import scrubbed_env
except ModuleNotFoundError as exc:  # package-qualified
    if exc.name != "codex_review_prompt":
        raise
    from lib.codex_review_prompt import scrubbed_env  # type: ignore[no-redef]

__all__ = ["HOME_VAR", "INSTRUCTION_FILES", "codex_home", "global_instructions", "refusal", "review_env"]

HOME_VAR = "SHIPWRIGHT_PANEL_CODEX_HOME"
PANEL_HOME_DIR = ".codex-panel"
INSTRUCTION_FILES = ("AGENTS.override.md", "AGENTS.md")


def codex_home(environ=None) -> Path:
    """The home the call runs in; resolved to an absolute path because the call runs in another directory."""
    env = os.environ if environ is None else environ
    named = env.get(HOME_VAR) or env.get("CODEX_HOME")
    if named:
        return Path(named).expanduser().resolve()
    panel = Path.home() / PANEL_HOME_DIR
    return (panel if panel.is_dir() else Path.home() / ".codex").resolve()


def global_instructions(home: Path) -> str:
    """The name of a non-empty global instruction file of ``home`` (``""`` = none). Unreadable counts as present."""
    for name in INSTRUCTION_FILES:
        path = Path(home) / name
        try:
            if path.exists() and path.read_bytes().strip():
                return name
        except OSError:
            return name
    return ""


def refusal(home: Path) -> str:
    """Why ``home`` may not be used (``""`` = it may): names the cause and the fix."""
    name = global_instructions(home)
    if not name:
        return ""
    return (f"the Codex home holds {name}, which Codex would send along with every question. Log in once into a separate empty home "
            f"(set CODEX_HOME to it and run `codex login`) and name it in {HOME_VAR}")


def review_env() -> tuple[dict[str, str], str]:
    """``(env, refusal)`` of a Codex review call: the transport's allowlisted environment (no key, no token) with
    ``CODEX_HOME`` set explicitly to the chosen home, and why that home may not be used (``""`` = it may)."""
    home = codex_home()
    return {**scrubbed_env(), "CODEX_HOME": str(home)}, refusal(home)
