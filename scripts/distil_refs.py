"""What a history bullet names and whether this checkout still has it (agent-docs B2-B4, maintainer tool).

Only a file or symbol of THIS repository can be "gone". Everything else (a model id, a glob, a path of
a target project, an ignored directory, a module that merely moved) is never a reason to delete.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

_BACKTICK_RE = re.compile(r"`([^`\n]+)`")
_PATH_EXT = (".py", ".md", ".json", ".sh", ".ps1", ".ts", ".tsx", ".yml", ".yaml", ".toml", ".jsonl")
_SOURCE_EXT = (".py", ".sh", ".ps1", ".ts", ".tsx", ".yml", ".yaml", ".md")
_SYMBOL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*(?:\(\))?$")
#: first path component of a target project, a tool's own folder or a build output
_FOREIGN_ROOTS = frozenset({"src", "app", "e2e", "dist", "build", "node_modules", "public", "supabase",
                            ".claude", ".worktrees", ".venv"})


def is_record(path: str) -> bool:
    """Shipwright's own records and run files; ``config/`` holds live settings and is not one."""
    parts = path.split("/")
    return parts[0] == ".shipwright" and parts[1:2] != ["config"]


@dataclass
class RepoIndex:
    """What exists now: tracked file paths and the identifiers found in tracked source text."""

    paths: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)
    words: set[str] = field(default_factory=set)
    root: Path | None = None

    @classmethod
    def build(cls, root: Path, tracked: list[str]) -> "RepoIndex":
        idx = cls(root=root)
        for rel in tracked:
            idx.paths.add(rel)
            # history and generated records must not keep a removed symbol alive
            if is_record(rel) or rel.startswith("CHANGELOG"):
                continue
            parts = rel.split("/")
            idx.names.update(parts)
            idx.names.update(p.rsplit(".", 1)[0] for p in parts)
            if not rel.endswith(_PATH_EXT):
                continue
            try:
                body = (root / rel).read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            idx.words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", body))
        return idx

    def has_path(self, token: str) -> bool:
        """A bare file name matches anywhere; a qualified path only as a whole-component suffix."""
        token = token.removeprefix("./").rstrip("/")
        if "/" not in token:
            return token in self.names or token in self.paths
        return token in self.paths or any(
            p.endswith("/" + token) or p.startswith(token + "/") or f"/{token}/" in p for p in self.paths)

    def has_symbol(self, token: str) -> bool:
        parts = [p for p in token.removesuffix("()").split(".") if p]
        return bool(parts) and (parts[-1] in self.words or parts[-1] in self.names)

    def moved(self, token: str) -> bool:
        """The qualified path is gone but a file of that name still exists somewhere else."""
        name = token.rstrip("/").rsplit("/", 1)[-1]
        return "/" in token.rstrip("/") and not self.has_path(token) and name in self.names

    def foreign(self, token: str) -> bool:
        """Not a path of this repository: another project's folder, or one git ignores here."""
        token = token.removeprefix("./")
        if self.has_path(token):
            return False
        if token.split("/", 1)[0] in _FOREIGN_ROOTS:
            return True
        if self.root is None:
            return False
        probe = subprocess.run(["git", "-C", str(self.root), "check-ignore", "-q", "--no-index", "--", token],
                               capture_output=True)
        return probe.returncode == 0


def references(text: str) -> tuple[list[str], list[str]]:
    """``(paths, symbols)`` named in backticks that a checkout can confirm or deny.

    Not checkable, so left out: templates (``{x}``, ``<x>``, ``*``), generated project artifacts
    (``.shipwright/``, JSON files), git refs, and anything that is neither a source file nor a name.
    """
    paths: list[str] = []
    symbols: list[str] = []
    for raw in _BACKTICK_RE.findall(text):
        token = raw.strip().split("::")[0].split(":")[0]
        if not token or any(c in token for c in "{}<>*?[]$ …=|\"'"):
            continue
        if is_record(token) or token.startswith(("~", "/", "-", "#", "origin/")) or re.match(r"^iterate-\d", token):
            continue
        last = token.rstrip("/").rsplit("/", 1)[-1]
        if token.endswith(_SOURCE_EXT) or (token.endswith("/") and "/" in token):
            paths.append(token)
        elif last.endswith(_PATH_EXT):
            continue
        elif "/" in token:  # ``lib/module.function``: the function is what can be confirmed
            if "." in last and _SYMBOL_RE.match(last):  # a model id such as ``z-ai/glm-4.6`` is none
                symbols.append(last)
        elif _SYMBOL_RE.match(token) and ("_" in token or "." in token or token.endswith("()")
                                           or re.search(r"[a-z][A-Z]", token)):
            symbols.append(token)
    return paths, symbols
