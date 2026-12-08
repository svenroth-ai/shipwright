"""gh_bridge — the single hardened, injectable GitHub CLI seam.

Every network call the grader makes goes through a ``GhRunner`` (a callable
returning :class:`GhResult`). The default :func:`run_gh` is a **list-arg,
``shell=False``** ``gh`` invocation (untrusted repo — never string-concat, plan
§14 A). Tests inject a fake runner returning canned payloads, so the whole
network layer is exercised **hermetically** — no live GitHub, no token.

Failures are classified, not swallowed: a ``403``/rate-limit is distinct from an
auth failure is distinct from a missing ``gh`` binary, so the signal modules can
degrade **deterministically** to the next tier or ``n/a``.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Callable

# The only host the grader asks about (FR-01.18/AC08): a literal github.com
# remote, as a URL (scheme://[user@]github.com[:port]/…) or in scp form
# ([user@]github.com:…). A company GitHub server, a lookalike host and a folder
# on disk do not match, so their owner/repo never reaches github.com.
_GITHUB_COM_RE = re.compile(
    r"^(?:(?:https?|ssh|git)://(?:[^/?#\\]*@)?github\.com(?::\d+)?/"
    r"|(?:[^@/:\\]+@)?github\.com:/?)",
    re.IGNORECASE,
)
# What follows the host: exactly OWNER/REPO.
_PATH_RE = re.compile(r"(?P<owner>[^/]+)/(?P<repo>[^/]+?)(?:\.git)?/?")
# GitHub owner/repo slugs are [A-Za-z0-9._-]; validate before either half is
# interpolated into a ``gh api`` REST path (defence-in-depth against a crafted
# remote injecting ``..``/odd path segments — gh only talks to GitHub, but keep
# the values well-formed).
_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")


@dataclass(frozen=True)
class GhResult:
    """Outcome of a ``gh`` call, with a classified failure kind."""

    ok: bool
    stdout: str = ""
    returncode: int = 0
    #: "" | "not_found" | "timeout" | "rate_limited" | "auth" | "http_error" | "subprocess"
    error: str = ""


#: A ``gh`` runner: ``(args, *, timeout) -> GhResult``. Injected in tests.
GhRunner = Callable[..., GhResult]


def _classify(stderr: str) -> str:
    low = stderr.lower()
    if "rate limit" in low or "rate-limit" in low or "403" in low:
        return "rate_limited"
    if ("authentication" in low or "gh auth login" in low or "401" in low
            or "not logged" in low or "requires authentication" in low):
        return "auth"
    return "http_error"


def run_gh(args: list[str], *, timeout: int = 30, input_text: str | None = None) -> GhResult:
    """Run ``gh <args>`` read-only, list-arg. Never raises — returns a GhResult.

    ``GH_HOST`` is pinned to github.com: only github.com remotes are enriched, and
    a company server named in the user's environment must not be asked instead.
    """
    try:
        proc = subprocess.run(
            ["gh", *args], capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout, input=input_text, check=False,
            env={**os.environ, "GH_HOST": "github.com"},
        )
    except FileNotFoundError:
        return GhResult(ok=False, error="not_found")
    except subprocess.TimeoutExpired:
        return GhResult(ok=False, error="timeout")
    except (OSError, subprocess.SubprocessError):
        return GhResult(ok=False, error="subprocess")
    if proc.returncode != 0:
        return GhResult(
            ok=False, stdout=proc.stdout or "", returncode=proc.returncode,
            error=_classify(proc.stderr or ""))
    return GhResult(ok=True, stdout=proc.stdout or "", returncode=0)


def _github_com_path(url: str) -> str | None:
    """The part after the host of a literal **github.com** remote, else ``None``."""
    if not isinstance(url, str):
        return None
    url = url.strip()
    host = _GITHUB_COM_RE.match(url)
    return url[host.end():] if host else None


def is_github_com_remote(url: str) -> bool:
    """True only when ``url`` is a literal **github.com** remote (not a GHE host)."""
    return _github_com_path(url) is not None


def owner_repo_from_remote(url: str) -> tuple[str, str] | None:
    """Extract ``(owner, repo)`` from a **github.com** remote URL, or ``None``."""
    path = _github_com_path(url)
    if path is None:
        return None
    match = _PATH_RE.fullmatch(path)
    if not match:
        return None
    owner, repo = match.group("owner"), match.group("repo")
    if not _SLUG_RE.match(owner or "") or not _SLUG_RE.match(repo or ""):
        return None
    if owner in (".", "..") or repo in (".", ".."):
        return None
    return owner, repo


def default_branch(gh: GhRunner, owner: str, repo: str) -> str:
    """The repo's default branch name (``""`` when it can't be determined)."""
    _result, data = gh_json(gh, ["repo", "view", f"{owner}/{repo}", "--json",
                                 "defaultBranchRef"])
    ref = data.get("defaultBranchRef") if isinstance(data, dict) else None
    name = ref.get("name") if isinstance(ref, dict) else None
    return name if isinstance(name, str) else ""


def gh_json(gh: GhRunner, args: list[str], *, timeout: int = 30) -> tuple[GhResult, Any]:
    """Run ``gh`` and JSON-parse stdout. ``data`` is ``None`` on failure/non-JSON."""
    result = gh(args, timeout=timeout)
    if not result.ok:
        return result, None
    try:
        return result, json.loads(result.stdout)
    except (json.JSONDecodeError, ValueError):
        return result, None
