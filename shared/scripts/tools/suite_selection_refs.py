#!/usr/bin/env python3
"""Reference half of F0's diff-driven unit selection (``suite_selection``): which
test units can read a changed file.

The question is answered from the source text, conservatively. A file is
referenced by a unit when a file of that unit NAMES it - a Python module by its
module name (``foo`` for ``foo.py``, the package name for ``__init__.py``), any
other file by its file name (``gate_catalog.json``). Names are followed through
the shared code: when ``shared/scripts/lib/a.py`` changes and ``shared/.../b.py``
names ``a``, every unit that names ``b`` is affected too, transitively. A
mention in a comment counts as a use: a needless run, never a wrong skip.

A file inside ``plugins/<p>/`` is only treated as referenced by ANOTHER unit's
file BY ITS OWN NAME when that file - or a file beside it, such as the ``conftest.py``
that builds the path - also names the plugin (``shipwright-iterate``) or the
``plugins`` directory itself; otherwise every plugin test that reads its own
``SKILL.md`` would claim every other plugin's ``SKILL.md`` too. Names reached through
the shared code (a ``shared/contracts`` module that imports the plugin file) need no
such companion: they name shared modules.

A file that cannot be read raises (the caller then runs every unit): a reader nobody
could read must never count as a reader of nothing.

Known limit (accepted, documented in docs/hooks-and-pipeline.md): a test that
walks a directory without naming the file it then reads is not seen. CI runs
every test on every PR and catches that.

ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import ast
import re
import subprocess  # nosec B404 - fixed argv, shell=False
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable

#: A file NAME: a word with an extension (``foo.py``, ``gate_catalog.json``, ``SKILL.md``).
_FILENAME = re.compile(r"\.[A-Za-z0-9_][A-Za-z0-9_\-]*(?:\.[A-Za-z0-9_\-]+)*"  # .gitignore
                       r"|[A-Za-z0-9_][A-Za-z0-9_\-]*(?:\.[A-Za-z0-9_\-]+)+")
#: A path segment inside a string literal (``"plugins"``, ``"shipwright-iterate"``).
_SEGMENT = re.compile(r"\.?[A-Za-z0-9_][A-Za-z0-9_.\-]*")  # .gitignore keeps its dot
#: A glob over a file type inside a literal (``"*.py"``, ``"**/*.md"``): a WALKER.
_GLOB_EXT = re.compile(r"\*(\.[A-Za-z0-9]+)\b")
#: Never index more than this per file (generated golden files can be huge; a name
#: is mentioned near the top of any real reader).
_MAX_BYTES = 2_000_000


def _python_refs(text: str) -> set[str] | None:
    """Imported module components and names, plus the segments of every string
    literal (a path built from parts, a dynamic import). None = not parseable."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    out: set[str] = set()
    prose = {id(n.value) for n in ast.walk(tree)  # docstrings and bare string statements
             if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    for node in ast.walk(tree):
        if id(node) in prose:
            continue
        if isinstance(node, ast.Import):
            for alias in node.names:
                out.update(alias.name.split("."))
        elif isinstance(node, ast.ImportFrom):
            out.update((node.module or "").split("."))
            out.update(alias.name for alias in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if not any(c.isspace() for c in node.value):  # a name or a path
                words = [node.value]
            else:  # a command line or a message: only its file names and paths count
                words = [w for w in node.value.split()
                         if "/" in w or _FILENAME.fullmatch(w.strip("`'\".,:;()"))]
            for word in words:
                for seg in _SEGMENT.findall(word):
                    out.add(seg)
                    out.update(seg.split("."))
            out.update("*" + ext for ext in _GLOB_EXT.findall(node.value))  # "**/*.py"
    out.discard("")
    return out


def tokens_of(text: str, rel: str = "") -> frozenset[str]:
    """The names a file USES. Python: its imports and string literals (prose in
    comments and docstrings-as-words does not count, so ``state`` in a sentence does
    not make a file a user of ``state.py``). Every file: any file name it mentions.
    An unparseable Python file falls back to every word (a needless run, never a skip)."""
    refs = _python_refs(text) if rel.endswith((".py", ".pyi")) else None
    if refs is not None:  # file names in Python count only inside string literals
        out = refs
    elif rel.endswith((".py", ".pyi")):
        out = {seg for tok in _SEGMENT.findall(text) for seg in (tok, *tok.split("."))}
    else:  # data / prose: any file name, plus quoted or path-like segments (a directory)
        out = {m.rstrip(".-") for m in _FILENAME.findall(text)}  # keep a leading dot
        out |= {seg for seg in re.findall(r"[\"'/]([A-Za-z0-9_][A-Za-z0-9_\-]*)", text)}
    out.discard("")
    # Requirement tags as ONE token (``FR-01.11/AC62``, dotted form normalised): the
    # pieces above split at the slash, and two tags in one file must not pair up.
    out.update(f"{fr}/{ac}" for fr, ac in _REQ_TAG.findall(text))
    return frozenset(out)


#: ``FR-01.11/AC62`` or ``FR-01.11.AC62`` anywhere in a file (a covers() tag).
_REQ_TAG = re.compile(r"\b(FR-\d+(?:\.\d+)*)[./](AC\d+)\b")


def names_of(rel: str) -> frozenset[str]:
    """The names by which a file is referred to."""
    path = PurePosixPath(rel)
    if path.name in ("__init__.py", "__main__.py"):  # imported / run as its package
        return frozenset({path.parent.name}) if path.parent.name else frozenset()
    if path.suffix in (".py", ".pyi"):
        return frozenset({path.name, path.stem})
    if not path.suffix and not path.name.startswith("."):  # prompts/<x>/user: via its dir
        return frozenset({path.name, path.parent.name} - {""})
    return frozenset({path.name})


@dataclass
class RefIndex:
    """Token sets of every file in each unit's own tree, plus the shared code."""

    unit_files: dict[str, list[frozenset[str]]] = field(default_factory=dict)
    shared_code: dict[str, frozenset[str]] = field(default_factory=dict)
    #: own tokens of each unit's ``test_*.py`` files (the requirement tags they carry)
    test_files: dict[str, list[frozenset[str]]] = field(default_factory=dict)
    _by_token: dict[str, set[str]] = field(default_factory=dict)

    def index_shared(self) -> None:
        for rel, toks in self.shared_code.items():
            for tok in toks:
                self._by_token.setdefault(tok, set()).add(rel)

    def closure(self, rel: str) -> frozenset[str]:
        """Names of ``rel`` plus the names of every shared code file that (transitively)
        names it."""
        names = set(names_of(rel))
        frontier, seen = set(names), {rel}
        while frontier:
            nxt: set[str] = set()
            for tok in frontier:
                for user in self._by_token.get(tok, ()):
                    if user not in seen:
                        seen.add(user)
                        nxt |= names_of(user) - names
            names |= nxt
            frontier = nxt
        return frozenset(names)

    def named_by_shared(self, names: frozenset[str]) -> bool:
        return any(self._by_token.get(n) for n in names)

    def walkers(self, suffix: str) -> set[str]:
        """Units with a file that globs ``*<suffix>`` AND names ``plugins`` (a repo-wide
        guard that reads every plugin file of that type without naming one)."""
        if not suffix:
            return set()
        want = {"plugins", "*" + suffix}
        return {u for u, files in self.unit_files.items() if any(want <= t for t in files)}

    def referencing_units(self, names: frozenset[str], plugin: str | None = None) -> set[str]:
        """Units with a file naming any of ``names`` (and, for a plugin file, the plugin
        or the plugins directory in the same file)."""
        hits = set()
        companions = {plugin, "plugins"} if plugin else None
        for unit_id, files in self.unit_files.items():
            for toks in files:
                if not names.isdisjoint(toks) and (
                        companions is None or not companions.isdisjoint(toks)):
                    hits.add(unit_id)
                    break
        return hits


def _read_tokens(path: Path, rel: str) -> frozenset[str] | None:
    """None = gone since ``git ls-files`` (a deletion races the index); any other
    read error raises - the caller then runs every unit."""
    try:
        with path.open("rb") as handle:
            data = handle.read(_MAX_BYTES + 1)
        if len(data) > _MAX_BYTES:  # a name past the cut would be missed: never guess
            raise OSError(f"{rel} is larger than {_MAX_BYTES} bytes - not indexed")
    except FileNotFoundError:
        return None
    return tokens_of(data.decode("utf-8", errors="ignore"), rel)


def _companions(toks: frozenset[str]) -> frozenset[str]:
    return frozenset(t for t in toks if t.startswith("shipwright-"))  # a NAMED plugin only


def build_index(root: Path, unit_dirs: dict[str, str], shared_code_prefix: tuple[str, ...],
                test_dirs: tuple[str, ...],
                runner: Callable[..., Any] = subprocess.run) -> RefIndex:
    """Read every tracked and untracked, non-ignored file once. Raises OSError /
    SubprocessError / RuntimeError on any git problem (the caller fails open to a full
    run)."""
    from scripts.tools.suite_worktree_diff import controlled_git_env  # one git env owner
    root = Path(root).resolve()
    proc = runner(  # nosec B603 - fixed argv, shell=False
        ["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"],
        cwd=str(root), env=controlled_git_env(), capture_output=True, text=True,
        encoding="utf-8", errors="replace", shell=False, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError("git ls-files failed")
    index = RefIndex({u: [] for u in unit_dirs})
    unit_rows: list[tuple[str, str, frozenset[str]]] = []
    beside: dict[str, set[str]] = {}  # directory -> plugin names its files mention
    ordered = sorted(unit_dirs.items(), key=lambda kv: -len(kv[1]))  # longest dir wins
    for rel in (p.replace("\\", "/") for p in (proc.stdout or "").split("\0") if p):
        owner = next((u for u, d in ordered if rel.startswith(d + "/")), None)
        in_shared_code = (rel.startswith(shared_code_prefix)
                          and not any(rel.startswith(t + "/") for t in test_dirs))
        if owner is None and not in_shared_code:
            continue
        toks = _read_tokens(root / rel, rel)
        if toks is None:
            continue
        if owner is not None:
            folder, name = rel.rsplit("/", 1) if "/" in rel else ("", rel)
            unit_rows.append((owner, folder, toks))
            if name.startswith("test_") and name.endswith(".py"):
                index.test_files.setdefault(owner, []).append(toks)
            beside.setdefault(folder, set()).update(_companions(toks))
        if in_shared_code:
            index.shared_code[rel] = toks
    for owner, folder, toks in unit_rows:  # a conftest/helper beside or above names it
        inherited = set(toks)
        parts = folder.split("/")
        for depth in range(1, len(parts) + 1):
            inherited |= beside.get("/".join(parts[:depth]), set())
        index.unit_files[owner].append(frozenset(inherited))
    index.index_shared()
    return index
