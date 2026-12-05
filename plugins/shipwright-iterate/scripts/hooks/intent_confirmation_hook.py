#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Claude Code hook: the recorded human confirmation of ``intent.md`` (campaign intent-pyramid, U2a1).

Two jobs, one script, registered in shipwright-iterate ONLY (one writer):

* PreToolUse Write/Edit/Bash/...: DENY a write to ``.shipwright/intent-confirmations.d/`` (the
  directory only this hook writes). Best effort against a forgetful agent, not a sandbox.
* PostToolUse ``AskUserQuestion``: re-parse ``intent.md`` from disk, compare it with the question text the human
  was shown, and append one chained record per confirmation question to
  ``.shipwright/intent-confirmations.d/<session_id>.<worktree>.jsonl`` of the worktree the session's run pointer
  (``iterate_active/<session_id>.json``) names. No pointer: the cwd's tree. A broken pointer: nothing is recorded. The same tool_use_id writes nothing twice.
  ``dwell_s`` is the time from the assistant's tool_use entry in the session transcript (``transcript_path``,
  tail only) to now; null when that cannot be found. No PreToolUse hook on AskUserQuestion (an untested blast
  radius on every session's dialogs); F11 never gates on it.

Fail-open: any error means no record (and no denial). A missing record is visible later, because F11
(``check_intent_confirmation``) reds a ``confirmed`` element that has none. Not available under Codex.
"""

from __future__ import annotations

import json
import posixpath
import re
import sys
import time
from datetime import datetime
from pathlib import Path

_DIR = ".shipwright/intent-confirmations.d"
_NAME = "intent-confirmations.d"
_SAFE = re.compile(r"[A-Za-z0-9._-]{1,128}")
_PATH_KEYS = ("file_path", "notebook_path", "path")
_SHELL = frozenset({"Bash", "PowerShell"})
_VERBS = frozenset({
    "tee", "cp", "mv", "rm", "rmdir", "del", "touch", "mkdir", "ln", "dd", "truncate", "install", "set-content", "add-content",
    "out-file", "new-item", "remove-item", "move-item", "copy-item", "clear-content", "rename-item", "ni", "sc", "ac"})
_GIT_WRITES = frozenset({"checkout", "restore", "reset", "stash", "clean", "rm", "mv"})
_GIT_OPT_ARG = frozenset({"-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--super-prefix", "--config-env", "--attr-source"})
_INTERPRETERS = frozenset({"python", "python3", "py", "uv", "node", "perl", "ruby", "pwsh", "powershell"})
_CODE_WRITE = re.compile(r"\.write|write_text|write_bytes|writeFile|open\([^)]*['\"][wax]", re.I)


def _norm(p: str) -> str:
    return p.replace("\\", "/").lower()


def _pieces(p: str) -> list[list[str]]:
    """``p`` lower-cased, backslashes and ``//`` collapsed, ``.``/``..`` resolved, per segment split on quotes, parens, commas."""
    flat = posixpath.normpath(re.sub(r"/+", "/", _norm(p))) if p.strip() else ""
    return [[x for x in re.split(r"[^\w.\-]+", s) if x] for s in flat.split("/")]


def _in_dir(p: str, bare: bool = False) -> bool:
    """Does ``p`` name ``.shipwright/intent-confirmations.d`` (two consecutive segments)?

    ``bare`` also accepts a leading ``intent-confirmations.d`` (a ``cd .shipwright`` happened, or the cwd is inside it).
    An unrelated directory of that name elsewhere is not the record folder.
    """
    segs = _pieces(p)
    return any(s and s[0] == _NAME and ((i > 0 and segs[i - 1] and segs[i - 1][-1] == ".shipwright") or (bare and i == 0))
               for i, s in enumerate(segs))


def _code_writes_dir(words: list[str]) -> bool:
    """An interpreter one-liner that writes and names both parts of the path (``Path('.shipwright') / 'intent-confirmations.d'``)."""
    if not words or _norm(words[0]).rsplit("/", 1)[-1].removesuffix(".exe") not in _INTERPRETERS:
        return False
    code = " ".join(words[1:])
    return bool(_CODE_WRITE.search(code)) and ".shipwright" in _norm(code) and _NAME in _norm(code)


def _glob_hit(w: str) -> bool:
    """A glob or git pathspec magic that may reach the folder without spelling its path."""
    return ("intent-confirmations" in _norm(w)) and (any(c in w for c in "*?[") or w.startswith(":("))


def _segments(command: str) -> list[tuple[list[str], list[str]]]:
    """Quote-aware split of a shell command into segments of ``(words, redirect targets)``."""
    segs: list[tuple[list[str], list[str]]] = []
    words: list[str] = []
    redirects: list[str] = []
    token, quote, redirect, started = "", "", False, False

    def end_token():
        nonlocal token, redirect, started
        if started:
            (redirects if redirect else words).append(token)
            redirect = False
        token, started = "", False

    for ch in command:
        if quote:
            if ch == quote:
                quote = ""
            else:
                token += ch
        elif ch in "'\"":
            quote, started = ch, True
        elif ch.isspace() and ch != "\n":
            end_token()
        elif ch in ";&|\n":
            end_token()
            redirect = False
            if words or redirects:
                segs.append((words, redirects))
                words, redirects = [], []
        elif ch == ">":
            end_token()
            redirect = True
        else:
            token, started = token + ch, True
    end_token()
    if words or redirects:
        segs.append((words, redirects))
    return segs


def _git_subcommand(args: list[str]) -> str | None:
    """The subcommand after git's global options (``-C wt``, ``-c k=v``, ``--git-dir[=]x``, ``--no-pager`` ...)."""
    i = 0
    while i < len(args):
        a = args[i]
        if not a.startswith("-"):
            return a.lower()
        i += 2 if (a == "-C" or a in _GIT_OPT_ARG) else 1      # the ``--opt=value`` form is one token
    return None


def _is_write(words: list[str]) -> bool:
    if not words:
        return False
    head = _norm(words[0]).rsplit("/", 1)[-1].removesuffix(".exe")
    if head == "git":
        sub = _git_subcommand(words[1:])
        return sub is not None and sub in _GIT_WRITES
    if head == "sed":
        return any(w.startswith("-i") or w == "--in-place" for w in words[1:])
    if head in _INTERPRETERS:
        return bool(_CODE_WRITE.search(" ".join(words[1:])))
    return head in _VERBS


def _shell_writes_dir(command: str, cwd: str = "") -> bool:
    # a relative path needs a cd into .shipwright somewhere in the command, or a cwd inside it
    bare = ".shipwright" in _norm(command) or any(".shipwright" in s for s in _pieces(cwd))
    for words, redirects in _segments(command):
        if any(_in_dir(r, bare) for r in redirects) or _code_writes_dir(words):
            return True
        if any(_in_dir(w, bare) or _glob_hit(w) for w in words) and _is_write(words):
            return True
    return False


def guard_decision(tool_name: str, tool_input: dict, cwd: str = "") -> str | None:
    """The reason to deny this tool call, or ``None``."""
    if tool_name in _SHELL:
        hit = _shell_writes_dir(str(tool_input.get("command") or ""), cwd)
    else:
        hit = any(isinstance(tool_input.get(k), str) and _in_dir(tool_input[k]) for k in _PATH_KEYS)
    if not hit:
        return None
    return (f"{_DIR}/ holds the recorded human confirmations of intent.md and is written only by the "
            "confirmation hook after a real AskUserQuestion dialog. Writing it yourself is forging a confirmation. "
            "Ask the question with AskUserQuestion instead.")


def project_root(cwd: str) -> Path | None:
    for parent in [Path(cwd), *Path(cwd).parents]:
        if (parent / ".git").exists():
            return parent
    return None


_TAIL_BYTES = 4 * 1024 * 1024


def dwell_seconds(payload: dict, tool_use_id: str, now: float) -> float | None:
    """Seconds since the transcript's tool_use entry for this call (tail of the file only); ``None`` on any failure."""
    try:
        path = Path(str(payload["transcript_path"]))
        with path.open("rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - _TAIL_BYTES))
            lines = fh.read().decode("utf-8", "replace").splitlines()
        for line in reversed(lines):
            if tool_use_id not in line:
                continue
            entry = json.loads(line)
            content = (entry.get("message") or {}).get("content")
            if entry.get("type") == "assistant" and isinstance(content, list) and any(
                    isinstance(c, dict) and c.get("type") == "tool_use" and c.get("id") == tool_use_id for c in content):
                started = datetime.fromisoformat(str(entry["timestamp"]).replace("Z", "+00:00")).timestamp()
                return max(0.0, round(now - started, 1))
    except Exception:  # noqa: BLE001 -- dwell is optional; it must never cost the record
        pass
    return None


def handle_payload(payload: dict, *, clock=time.time) -> dict | None:
    """Act on one hook payload; returns a PreToolUse deny object or ``None``."""
    event, tool = payload.get("hook_event_name"), payload.get("tool_name")
    tool_input = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}
    cwd, tuid = payload.get("cwd"), payload.get("tool_use_id")
    if event == "PreToolUse" and tool != "AskUserQuestion":     # the guard; AskUserQuestion is not registered for PreToolUse
        if not (isinstance(cwd, str) and project_root(cwd)):
            return None            # not inside a git project: fail open like every other hook
        reason = guard_decision(str(tool), tool_input, cwd)
        if reason:
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                           "permissionDecisionReason": reason}}
        return None
    if tool != "AskUserQuestion" or not (isinstance(cwd, str) and isinstance(tuid, str) and _SAFE.fullmatch(tuid)):
        return None
    from lib.intent_active_root import resolve_active_root
    from lib.intent_confirmation import DE_REL, INTENT_REL, append_records, build_records, now_ts
    from lib.intent_recompute import committed_sidecar

    session = str(payload.get("session_id") or "")
    root = asked_in = project_root(cwd)
    if root is not None:
        root, why = resolve_active_root(root, session)     # the run's own worktree, not the asking session's cwd (U2b)
        if (asked_in / INTENT_REL).is_file():     # a note only when this tree has an intent.md (an intent question could lose a record); other trees stay silent
            if root is None:
                print(f"intent_confirmation_hook: {why}; nothing recorded", file=sys.stderr)
            elif not (root / INTENT_REL).is_file():
                print(f"intent_confirmation_hook: the run's worktree {root} has no intent.md; nothing recorded", file=sys.stderr)
    if root is None or not (root / INTENT_REL).is_file():
        return None            # no intent.md here: an "Intent" question is just a question
    if event != "PostToolUse":
        return None
    text = (root / INTENT_REL).read_text(encoding="utf-8")
    de_text = committed_sidecar(root, DE_REL) if "Stand v" in json.dumps(tool_input) else None      # only a confirmation question needs it; the German sidecar as COMMITTED at HEAD, never the editable working copy (U2b-2)
    records = build_records(tool_input, payload.get("tool_response"), text, ts=now_ts(), session_id=session,
                            tool_use_id=tuid, dwell_s=dwell_seconds(payload, tuid, clock()),
                            permission_mode=payload.get("permission_mode") if isinstance(payload.get("permission_mode"), str) else None,
                            de_text=de_text)
    if records and not append_records(root, session, tuid, records, slug=re.sub(r"[^A-Za-z0-9._-]", "-", root.name)[:60]):
        print("intent_confirmation_hook: records were built but none was appended (lock timeout, torn earlier write, a repeated call or an unusable session id)", file=sys.stderr)
    return None


def _find_shared_scripts() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "shared" / "scripts"
        if candidate.is_dir():
            return candidate
    return here.parents[4] / "shared" / "scripts"


def read_payload(stream) -> object:
    """The hook payload from a BYTE stream, decoded strictly as UTF-8 on every platform.

    ``json.load(sys.stdin)`` decodes with the console code page (cp1252 on Windows) while Claude Code sends UTF-8, so the German
    question text arrived garbled and the recompute gate (U2b-2) marked every record unverified (U2b-4). Invalid bytes raise, and
    ``main`` records nothing for them (fail open, a note on stderr).
    """
    try:
        return json.loads(stream.read().decode("utf-8"))
    except UnicodeDecodeError:
        print("intent_confirmation_hook: the hook payload is not valid UTF-8; nothing recorded", file=sys.stderr)
        raise


def main() -> int:
    try:
        sys.path.insert(0, str(_find_shared_scripts()))
        payload = read_payload(sys.stdin.buffer)
        decision = handle_payload(payload) if isinstance(payload, dict) else None
    except Exception:  # noqa: BLE001 -- a hook must never crash the turn
        return 0
    if decision is not None:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())
