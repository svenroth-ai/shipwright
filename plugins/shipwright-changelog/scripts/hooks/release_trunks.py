"""The one rule "which branches are a trunk" shared by the release guard hook and ``release.py`` (D89, unit U7). Stdlib only.

A trunk is a branch a release is cut on directly, with no PR. ``prepare`` asks the remote once for its default branch and stores
``trunk`` and ``trunk_source`` (``remote``, ``local`` or ``fallback``) in the run state (``release_event.trunk``); every later
reader takes the trunks from there, so the hook never asks the remote (D90). The trunks are the stored default branch first (the PR
base), then ``main`` and ``develop`` always (the prose named both before F5), and ``master`` too while the default branch could not
be asked. A run state without the trunk facts (written before F5, or not yet by ``prepare``) gets ``main``, ``develop`` and
``master``: the hook's fixed list before U7, so an older state never protects less than it did.

Loaded by ``release_guard.py`` from its own directory and by ``lib/release_event.py`` by path.
"""

from __future__ import annotations

import re
from fnmatch import fnmatchcase
from typing import Any, Iterable

DEVELOP = "develop"  # the second trunk SKILL.md has always named next to the default branch
ALWAYS = ("main", DEVELOP)  # the trunks the prose named before F5 ("not main/develop"): F5 adds the remote's default, never removes one
UNKNOWN_EXTRA = ("master",)  # when the remote could not be asked, the other common default branch counts as a trunk too
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,99}")  # a branch name that is safe in a push line and a --base value
_GLOB = re.compile(r"[*?\[]")


def trunks(state: dict[str, Any]) -> tuple[str, ...]:
    """The trunks of the release whose run state is ``state``, the stored default branch first (see the module docstring)."""
    base = state.get("trunk")
    base = base if isinstance(base, str) and BRANCH.fullmatch(base) else "main"
    extra = UNKNOWN_EXTRA if state.get("trunk_source") not in ("remote", "local") else ()
    return tuple(dict.fromkeys((base, *ALWAYS, *extra)))


def names_a_trunk(ref: str, names: Iterable[str]) -> bool:
    """``ref`` (a destination branch name, ``refs/heads/`` already cut off) is one of ``names``, or a glob that matches one.
    A glob is matched like a shell pattern (``*``, ``?``, ``[...]``), a superset of what git accepts in a refspec, so a pattern
    that could reach a trunk counts as a trunk push (a deny that should not happen only stops a push during a release)."""
    if _GLOB.search(ref):
        return any(fnmatchcase(name, ref) for name in names)
    return ref in names
