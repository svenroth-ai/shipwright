"""What a push sends, as the release guard judges it (D89 follow-up, unit U7). Stdlib only, loaded by ``release_guard.py``.

The guard (``release_guard.py``) knows a release is in progress and that the command is outward; this module answers which
commits the command publishes, so each can be judged by the release rule (``release_merge_proof.accepts``):

- ``gh release create``, and a push that sends only tags: the release tag's commit (D38(6), F-S3-1);
- ``gh pr merge``: HEAD (the merge publishes what the release branch holds, stop 3, D109);
- a trunk push: HEAD (the current branch, ``HEAD`` or ``@``), and any other source a refspec sends to a trunk (``HEAD~3:main``,
  ``feature:main``: that commit lands on the trunk, not HEAD);
- ``<src>:refs/tags/vX`` makes the remote tag from ``<src>``: its commit, on and off the trunk; the local tag is judged as well only
  when some tag goes as it is (``refs/tags/vX``, ``tag vX``, ``--tags``) or a branch goes too;
- a push that sends every tag (``--tags``, ``--mirror``, ``refs/tags/*``): every other local tag that would publish a commit no
  remote-tracking ref of that remote reaches and that the release commit does not contain is a **stray tag** and is denied, unless
  the remote already holds it (asked once, only then: the same exception as the guard's tag lookup).

Each pair is ``(subject, commit)``: the subject names it in the deny message. A commit that cannot be resolved is ``""``, which no
release rule accepts: a push the guard cannot judge while a release is active is denied, never let through. The caller supplies
``git(*args) -> (exit_code, stdout)`` that answers ``(1, "")`` on a git error or timeout (never raises).
"""

from __future__ import annotations

import re
from typing import Callable

from release_guard_commands import Action
from release_trunks import names_a_trunk

Git = Callable[..., "tuple[int, str]"]
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")  # a configured remote's name (not a URL or a path)


def commit_of(git: Git, rev: str) -> str:
    code, out = git("rev-parse", "--verify", "-q", "--end-of-options", f"{rev}^{{commit}}")
    return out.strip() if code == 0 else ""


def pairs(git: Git, action: Action, *, version: str, trunk_push: bool, trunks: tuple[str, ...]) -> list[tuple[str, str]]:
    """The ``(subject, commit)`` pairs ``action`` publishes (see the module docstring). HEAD comes first on a trunk push, so the deny
    message names it as before U7."""
    tag = f"v{version}"
    tagged = commit_of(git, f"refs/tags/{tag}") or commit_of(git, "HEAD")  # no local tag yet: nothing verified has been tagged, judge HEAD
    if action.kind == "merge":  # gh pr merge leaves HEAD on what the PR holds: judged by HEAD (stop 3, D109)
        return [("HEAD", commit_of(git, "HEAD"))]
    if action.kind != "push":  # gh release create publishes the tag
        return [(f"the tag {tag}", tagged)]
    out: list[tuple[str, str]] = []
    if trunk_push:
        out.append(("HEAD", commit_of(git, "HEAD")))
        out += [(src, commit_of(git, src)) for src, dst in action.branch_sources if names_a_trunk(dst, trunks)]
    elif not action.tag_sources or action.whole_tags or action.refs or action.all_refs:
        out.append((f"the tag {tag}", tagged))
    out += [(src, commit_of(git, src)) for src in action.tag_sources]
    return out


def stray_tags(git: Git, *, version: str, remote: str, release: str) -> list[str]:
    """The local tags besides ``v<version>`` a push of every tag would publish with unverified content: their commit is neither
    reached by a remote-tracking ref of ``remote`` nor contained in the release commit, and the remote does not hold the tag yet.
    A git error is a stray of its own (the push cannot be judged)."""
    code, listed = git("for-each-ref", "--format=%(refname:strip=2) %(objectname) %(objecttype) %(*objectname) %(*objecttype)", "refs/tags")
    if code != 0:
        return ["(the local tags could not be listed)"]
    peeled: dict[str, tuple[str, str]] = {}  # name -> (tag object, commit)
    for line in listed.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == "commit":
            peeled[parts[0]] = (parts[1], parts[1])
        elif len(parts) == 5 and parts[4] == "commit":
            peeled[parts[0]] = (parts[1], parts[3])  # an annotated tag: its commit is the peeled object; a tree or blob tag carries no code
    peeled.pop(f"v{version}", None)
    if not peeled:
        return []
    known = [f"--remotes={remote}"] if _NAME.fullmatch(remote) else []  # a URL or a path has no tracking refs: nothing counts as published
    code, out = git("rev-list", "--tags", "--not", *known, *([release] if release else []))  # one call, whatever the number of tags
    if code != 0:
        return ["(the tags' commits could not be compared with the remote's branches)"]
    unpublished = set(out.split())
    candidates = {name: obj for name, (obj, commit) in peeled.items() if commit in unpublished}
    if not candidates:
        return []
    code, out = git("ls-remote", "--tags", "--end-of-options", remote or "origin", timeout=8)  # only on a would-be deny
    held = {parts[1].removeprefix("refs/tags/"): parts[0] for parts in (line.split() for line in out.splitlines()) if len(parts) == 2} if code == 0 else {}
    return sorted(name for name, obj in candidates.items() if held.get(name) != obj)
