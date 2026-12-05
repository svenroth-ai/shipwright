#!/usr/bin/env python3
"""Which changed file can reach which bound scenario test (intent-pyramid U8a, second half of the selection).

A changed file reaches a test when the test (or a helper it imports from its own folder tree) NAMES the
file: a Python module by its module name, any other file by its file name (``suite_selection_refs`` owns
that reading). Names are followed through the code that names them, hop by hop: hop 0 = the test names the
changed file itself, hop 1 = the test names a file that names it, and so on up to ``max_hops``. The hop
count is the distance, and the selection ranks by it (nearer = a stronger claim).

Conservative in the same way as F0's unit selection: a mention in a comment-free string literal counts as
a use, a generic name (``config``, ``SKILL.md``) would reach everything and is therefore listed in the
config's ``ignore_names`` instead of being followed. Known limit: a test that walks a directory without
naming the file it reads is not seen (CI runs every test on every PR).

Pure over a ``Graph`` built once from the tracked files; ``build_graph`` is the only reader of the disk.
ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS.parent))

from scripts.tools.suite_selection_refs import names_of, tokens_of  # noqa: E402

CODE_PREFIXES = ("plugins/", "shared/", "scripts/")
FR_ID = re.compile(r"\bFR-\d+\.\d+\b")
_MAX_BYTES = 2_000_000


def is_test_path(rel: str) -> bool:
    """A file in a test tree (``tests/``, ``integration-tests/``) or a conftest: the readers, never the code
    that is read. A ``test_*.py`` OUTSIDE a test tree (``shipwright-test``'s ``test_runner.py``) is code."""
    parts = PurePosixPath(rel).parts
    return parts[-1] == "conftest.py" or "tests" in parts[:-1] or "integration-tests" in parts[:-1]


@dataclass
class Graph:
    """Token sets of the code files and the reverse index, plus every test-side python file."""

    code_tokens: dict[str, frozenset[str]] = field(default_factory=dict)
    by_token: dict[str, set[str]] = field(default_factory=dict)
    test_tokens: dict[str, frozenset[str]] = field(default_factory=dict)
    test_frs: dict[str, frozenset[str]] = field(default_factory=dict)
    by_dir_stem: dict[tuple[str, str], str] = field(default_factory=dict)  # (dir, stem) -> rel


def _read(path: Path) -> str | None:
    try:
        with path.open("rb") as handle:
            data = handle.read(_MAX_BYTES + 1)
    except OSError:
        return None
    return None if len(data) > _MAX_BYTES else data.decode("utf-8", errors="ignore")


def build_graph(root: Path, files: list[str]) -> Graph:
    """Read every tracked file once: code under plugins/shared/scripts, and every test-side python file."""
    graph = Graph()
    for rel in files:
        in_code = rel.startswith(CODE_PREFIXES) and not is_test_path(rel)
        is_test_py = rel.endswith(".py") and is_test_path(rel)
        if not (in_code or is_test_py):
            continue
        text = _read(Path(root) / rel)
        if text is None:
            continue
        toks = tokens_of(text, rel)
        if in_code:
            graph.code_tokens[rel] = toks
            for tok in toks:
                graph.by_token.setdefault(tok, set()).add(rel)
        else:
            graph.test_tokens[rel] = toks
            graph.test_frs[rel] = frozenset(FR_ID.findall(text))
            path = PurePosixPath(rel)
            graph.by_dir_stem[(str(path.parent), path.stem)] = rel
    return graph


def test_root_of(rel: str) -> str:
    """The pytest root a test file belongs to: ``integration-tests`` or the path up to its ``tests`` folder."""
    parts = PurePosixPath(rel).parts
    if parts and parts[0] == "integration-tests":
        return "integration-tests"
    for i, part in enumerate(parts[:-1]):
        if part == "tests":
            return "/".join(parts[: i + 1])
    return str(PurePosixPath(rel).parent)


def test_closure(graph: Graph, rel: str) -> tuple[frozenset[str], frozenset[str], frozenset[str]]:
    """``(tokens, member files, FR ids)`` of a test file plus the same-tree helpers it imports.

    The helpers are the python files of its own folder or a parent folder that the test (or an already merged
    helper) names by module name, plus every ``conftest.py`` on the way up; merged recursively."""
    members: set[str] = set()
    todo = [rel]
    while todo:
        cur = todo.pop()
        if cur in members:
            continue
        members.add(cur)
        folder = PurePosixPath(cur).parent
        stop = PurePosixPath(test_root_of(rel))  # pytest runs one root: nothing above it belongs to the test
        dirs = [d for d in (folder, *folder.parents) if d == stop or stop in d.parents]
        for tok in graph.test_tokens.get(cur, ()):
            for d in dirs:
                hit = graph.by_dir_stem.get((str(d), tok))
                if hit and hit not in members:
                    todo.append(hit)
        for d in dirs:
            conf = graph.by_dir_stem.get((str(d), "conftest"))
            if conf and conf not in members:
                todo.append(conf)
    tokens: set[str] = set()
    frs: set[str] = set()
    for member in members:
        tokens |= graph.test_tokens.get(member, frozenset())
        frs |= graph.test_frs.get(member, frozenset())
    return frozenset(tokens), frozenset(members), frozenset(frs)


def names_by_hop(graph: Graph, changed: str, ignore: frozenset[str], max_hops: int) -> list[frozenset[str]]:
    """Hop 0 = the names of ``changed``; hop h = names of code files that name a hop h-1 name."""
    seen_names = set(names_of(changed)) - ignore
    layers: list[frozenset[str]] = [frozenset(seen_names)]
    seen_files = {changed}
    frontier = set(layers[0])
    for _ in range(max_hops):
        users = {u for tok in frontier for u in graph.by_token.get(tok, ())} - seen_files
        seen_files |= users
        fresh = {n for u in users for n in names_of(u)} - seen_names - ignore
        if not fresh:
            break
        layers.append(frozenset(fresh))
        seen_names |= fresh
        frontier = fresh
    return layers


def reach_hop(layers: list[frozenset[str]], tokens: frozenset[str]) -> int | None:
    """The smallest hop whose names the test names; ``None`` = not reached."""
    for hop, names in enumerate(layers):
        if not names.isdisjoint(tokens):
            return hop
    return None
