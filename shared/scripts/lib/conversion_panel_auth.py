"""Who may send what to an outside provider, and how many calls are left (campaign dfp-binding, unit G12).

``panel_authorization.json`` is written by the operator and committed before the campaign starts: the repository's identity, the routes, the payload class
(the candidate's own source and the text of the plugin's acceptance criteria, nothing else), a total call budget, an expiry and who confirmed it. It is read
from the main branch (``git show refs/remotes/origin/main:<path>``), never from the candidate checkout, so a branch cannot grant itself the right; ``touches_authorization`` and ``touches_any_authorization``
tells a checker that a diff edited it. Without a readable, matching, unexpired ``yes`` the external voices are off and every candidate resolves to ``later``.
At a repository that has no authorization the legs are off by default.

The ledger (``panel_ledger.json``, append-only, tracked) holds one reservation per call, written and committed **before** the call is sent: a retry in a fresh
worktree sees earlier attempts, and a crash after dispatch keeps the reservation (the voice is not asked again; the row is ``later``). The budget is the
number of reservations.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

__all__ = ["AUTH_FILE", "LEDGER_FILE", "PAYLOAD_CLASS", "Ledger", "authorization", "commit_of", "commit_paths", "fetch_ref", "has_remote", "repo_identity", "touches_any_authorization", "touches_authorization"]

AUTH_FILE = "panel_authorization.json"
LEDGER_FILE = "panel_ledger.json"
PAYLOAD_CLASS = "candidate-source-and-acceptance-criteria"
_KEYS = {"version", "repo", "routes", "payload_class", "call_budget", "expires", "confirmed_by", "external"}
#: The one ref the permission is read from: the full name, so a local tag or branch called "origin/main" can never stand in for the remote one.
MAIN_REF = "refs/remotes/origin/main"
#: Both voices go through the OpenRouter chat leg only (no tools). The Codex route is not allowed: it can read the local disk, and text hidden in a test could make it send a secret out.
_ROUTES = {"gpt": {"openrouter"}, "glm": {"openrouter"}}


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)


def repo_identity(repo: Path, remote_url: str | None = None) -> str:
    """A short stable id of the repository: the origin URL without credentials, scheme or ``.git``, hashed."""
    url = remote_url if remote_url is not None else _git(repo, "config", "--get", "remote.origin.url").stdout.strip()
    norm = re.sub(r"^[a-z+]+://", "", url.strip().lower())
    norm = re.sub(r"^[^@/]+@", "", norm).replace(":", "/").removesuffix(".git").strip("/")
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16] if norm else ""


def authorization(repo: Path, rel: str, *, ref: str = MAIN_REF, identity: str | None = None, now: datetime | None = None) -> tuple[dict | None, str]:
    """``(authorization, "")`` when the main branch holds a valid, matching, unexpired ``yes`` for the external legs, else ``(None, why not)``."""
    shown = _git(repo, "show", f"{ref}:{rel}")
    if shown.returncode != 0:
        return None, f"{rel} is not committed on {ref}"
    try:
        data = json.loads(shown.stdout.lstrip("﻿"))
    except ValueError:
        return None, f"{rel} on {ref} is not JSON"
    if not isinstance(data, dict) or set(data) != _KEYS or data.get("version") != 1:
        return None, f"{rel} on {ref} has other fields than the authorization's"
    if data["external"] != "yes":
        return None, "the operator answered no to the external voices"
    if data["payload_class"] != PAYLOAD_CLASS:
        return None, "the authorization names another payload class than the panel sends"
    if not isinstance(data["call_budget"], int) or isinstance(data["call_budget"], bool) or data["call_budget"] < 0:
        return None, "the call budget is not a whole number"
    if not (isinstance(data["routes"], dict) and set(data["routes"]) == set(_ROUTES) and all(isinstance(v, list) and set(v) <= _ROUTES[k] and v for k, v in data["routes"].items())):
        return None, "the routes are not the panel's (both voices: openrouter only; the Codex route can read local files and is not allowed)"
    if not str(data["confirmed_by"]).strip():
        return None, "the authorization names nobody who confirmed it"
    try:
        expires = datetime.fromisoformat(str(data["expires"]))
    except ValueError:
        return None, "the expiry is not a date"
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= (now or datetime.now(timezone.utc)):
        return None, "the authorization has expired"
    mine = identity if identity is not None else repo_identity(repo)
    if not mine or data["repo"] != mine:
        return None, "the authorization is for another repository"
    return data, ""


def fetch_ref(repo: Path, ref: str = MAIN_REF) -> bool:
    """Bring ``ref`` up to date before the authorization is read, so a revoked permission is not trusted from a stale tracking ref. ``False`` when the remote did not answer
    (the read then uses what is there: the caller records the commit it used)."""
    parts = ref.split("/")
    if len(parts) < 4 or parts[:2] != ["refs", "remotes"]:
        return False
    remote, branch = parts[2], "/".join(parts[3:])
    try:
        return _git(repo, "fetch", "--quiet", remote, f"+refs/heads/{branch}:{ref}").returncode == 0
    except subprocess.TimeoutExpired:
        return False


def has_remote(repo: Path) -> bool:
    return bool(_git(repo, "config", "--get", "remote.origin.url").stdout.strip())


def commit_of(repo: Path, ref: str = MAIN_REF) -> str:
    """The commit ``ref`` points at (the authorization is read from exactly this one), or ``""``."""
    done = _git(repo, "rev-parse", "--verify", "--quiet", ref)
    return done.stdout.strip() if done.returncode == 0 else ""


def touches_authorization(repo: Path, rel: str, base: str = MAIN_REF) -> bool:
    """True when the branch's diff against ``base`` (merge base to the working tree) edits the authorization file: a branch cannot change its own right."""
    done = _git(repo, "diff", "--name-only", "--no-renames", f"{base}...HEAD", "--", rel)
    work = _git(repo, "status", "--porcelain", "--no-renames", "--", rel)
    return bool(done.stdout.strip()) or bool(work.stdout.strip()) or done.returncode != 0


def touches_any_authorization(repo: Path, base: str = MAIN_REF) -> bool:
    """True when the branch adds or edits ANY ``panel_authorization.json`` (another campaign's too): a campaign unit never grants a right, here or elsewhere."""
    done = _git(repo, "diff", "--name-only", "--no-renames", f"{base}...HEAD")
    work = _git(repo, "status", "--porcelain", "--no-renames", "--untracked-files=all")
    paths = done.stdout.splitlines() + [ln[3:] for ln in work.stdout.splitlines()]
    return done.returncode != 0 or any(p.strip().strip(chr(34)).endswith(AUTH_FILE) for p in paths)


class Ledger:
    """The append-only list of reservations. ``reserve`` writes (and calls ``commit``) before it returns True; it returns False when the budget is used up."""

    def __init__(self, path: Path, budget: int, commit=None, meta: dict | None = None):
        """``meta`` (for example the commit of the authorization) is written into every reservation."""
        self.path, self.budget, self._commit, self.meta = Path(path), budget, commit, dict(meta or {})
        try:
            self.entries = json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else []
        except (OSError, ValueError):
            self.entries = None
        if not isinstance(self.entries, list):
            raise ValueError(f"{self.path} is not a ledger (a JSON list)")

    @property
    def used(self) -> int:
        return len(self.entries)

    def reserve(self, voice: str, test: str, dossier: str, at: str, screen: list[str] | None = None) -> str:
        """``"ok"`` (reserved, committed), ``"asked"`` (this voice was already asked for this test: one ask, whatever became of it, so a crash after
        the dispatch is never re-sent) or ``"over_budget"``."""
        if any(e.get("voice") == voice and e.get("test") == test for e in self.entries):
            return "asked"
        if self.used >= self.budget:
            return "over_budget"
        self.entries.append({"voice": voice, "test": test, "dossier": dossier, "at": at, "state": "reserved", "screen": list(screen or []), **self.meta})   # screen: what the content screen found (always none here: a hit never reaches a call)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")   # a torn write must not leave an unreadable ledger
        tmp.write_text(json.dumps(self.entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.path)
        if self._commit is not None:
            self._commit(self.path, f"chore(panel): reserve call {voice} for {test}")
        return "ok"


def commit_paths(repo: Path, path: Path, message: str) -> None:
    """Commit one file (the ledger) so that a retry in a fresh worktree sees it. Hooks are not skipped; a refusal raises."""
    rel = path.resolve().relative_to(repo.resolve()).as_posix()
    # an explicit identity and no signing: the commit must not depend on the machine's git configuration (a CI runner has no user.name or user.email); hooks still run
    ident = ("-c", "user.name=Shipwright panel", "-c", "user.email=panel@shipwright.invalid", "-c", "commit.gpgsign=false")
    for step, args in (("add", ("add", "--", rel)), ("commit", (*ident, "commit", "-m", message, "--", rel))):
        done = _git(repo, *args)
        if done.returncode != 0:
            raise RuntimeError(f"git {step} of the panel ledger failed: {(done.stderr or done.stdout).strip()[:300]}")
