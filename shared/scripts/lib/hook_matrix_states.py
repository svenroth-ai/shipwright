"""Project states the hook matrix runs a hook in, besides the idle project (root-files campaign R1e-2b, BRIEF 16(a)).

The idle matrix (``hook_matrix_fixture``) gives every hook an empty project: no iterate, no armed gate, no
review transcript. The hooks that read those states are exactly the ones that touch the moved files in a
real session, so R3 cannot rest on idle alone. Each ``State`` is applied to a fresh copy of a fixture
(migrated and the legacy control alike, AFTER the copy: a linked worktree holds an absolute path) and may
move the hook's working directory or reshape its input. A state only goes to the hooks it concerns
(``events``), so the matrix stays one run per case and state, not a cross product of everything.

The states are built from files and git, never by running the hooks under test (an old release's hook
must not set up the state it is judged on). The probe report names the states that actually ran.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import hook_matrix_fixture as _fx

SESSION = "hook-matrix"  # the session id ``hook_matrix.hook_env`` and ``stdin_for`` give every hook
RUN_ID = "iterate-2026-01-01-hook-matrix"
SLUG = "hook-matrix"
SLASH_PROMPT = "/shipwright-iterate --type change fix the matrix"
#: A reply every review hook reads as a review (the code reviewer's documented shape, fenced).
REVIEW_REPLY = '```json\n{"section": "s1", "review": []}\n```'
_FAILED_REPLY = "I could not finish the review: the diff was too large."


class StateError(ValueError):
    """A state that could not be built: the run is unjudged (the probe exits 2), never a silent idle run."""


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def worktree_of(root: Path) -> Path:
    return root / ".worktrees" / SLUG


def _reviews_json(root: Path) -> None:
    _write_json(root / ".shipwright" / "planning" / "iterate" / RUN_ID / "reviews.json", {"reviews": {}})


def _iterate_active(root: Path) -> None:
    """A running iterate: the session's run pointer and its linked worktree (the shape ``setup_iterate_worktree``
    leaves), so the Stop and tool hooks that follow the pointer reach the worktree."""
    _fx._git(root, "worktree", "add", "-q", "-b", f"iterate/{SLUG}", str(worktree_of(root)))
    _write_json(root / ".shipwright" / "iterate_active" / f"{SESSION}.json", {
        "run_id": RUN_ID, "slug": SLUG, "branch": f"iterate/{SLUG}", "worktree_path": str(worktree_of(root)),
        "main_root": str(root), "session_id": SESSION, "created_at": "2026-01-01T00:00:00Z"})
    _reviews_json(root)


def marker_name() -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", SESSION)[:60]
    return f"{stem}-{hashlib.sha256(SESSION.encode()).hexdigest()[:12]}.json"


def _gate_armed(root: Path) -> None:
    """The worktree gate armed for the session (a slash command or Skill call arms it): the marker file the gate
    reads (name rule of ``iterate_worktree_gate_state._marker_path``; a test proves the gate really denies)."""
    _write_json(root / ".shipwright" / "runtime" / "iterate-worktree-gate" / marker_name(),
                {"armed_at": time.time(), "source": "slash-command"})


def _transcript(reply: str) -> Callable[[Path], None]:
    """A review subagent's transcript at the path ``stdin_for`` names: the spawn prompt (naming the run) and the
    reviewer's last reply, plus the run's ``reviews.json`` the salvage hook checks first."""
    def apply(root: Path) -> None:
        _reviews_json(root)
        lines = [{"role": "user", "content": f"Review this section. run_id: {RUN_ID}"},
                 {"role": "assistant", "content": reply}]
        (root / "_transcript.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    return apply


@dataclass(frozen=True)
class State:
    name: str
    events: tuple[str, ...]  # hook events the state is given to
    apply: Callable[[Path], None]
    in_worktree: bool = False  # the hook's cwd is the linked worktree, not the main checkout
    prompt: str | None = None  # the user prompt a UserPromptSubmit hook receives

    def workdir(self, root: Path) -> Path:
        return worktree_of(root) if self.in_worktree else root

    def build(self, root: Path) -> None:
        try:
            self.apply(root)
        except (OSError, subprocess.SubprocessError) as exc:
            raw = exc.stderr if isinstance(exc, subprocess.CalledProcessError) else None
            detail = (raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw or str(exc)).strip()
            raise StateError(f"state {self.name} could not be built: {detail}") from exc


_ALL = ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop", "SubagentStop")
STATES = (
    State("iterate-active", _ALL, _iterate_active, in_worktree=True),
    State("gate-armed", ("PreToolUse", "UserPromptSubmit"), _gate_armed),
    State("slash-command", ("UserPromptSubmit",), lambda root: None, prompt=SLASH_PROMPT),
    State("review-transcript", ("SubagentStop",), _transcript(REVIEW_REPLY)),
    State("review-failed", ("SubagentStop",), _transcript(_FAILED_REPLY)),
)
assert len({s.name for s in STATES}) == len(STATES), "duplicate state name"


def for_event(event: str) -> list[State]:
    return [s for s in STATES if event in s.events]
